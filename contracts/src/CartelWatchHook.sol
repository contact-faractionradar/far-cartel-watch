// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {BaseHook} from "@openzeppelin/uniswap-hooks/src/base/BaseHook.sol";
import {Hooks} from "@uniswap/v4-core/src/libraries/Hooks.sol";
import {IPoolManager, SwapParams} from "@uniswap/v4-core/src/interfaces/IPoolManager.sol";
import {PoolKey} from "@uniswap/v4-core/src/types/PoolKey.sol";
import {PoolId, PoolIdLibrary} from "@uniswap/v4-core/src/types/PoolId.sol";
import {BalanceDelta} from "@uniswap/v4-core/src/types/BalanceDelta.sol";
import {BeforeSwapDelta, BeforeSwapDeltaLibrary} from "@uniswap/v4-core/src/types/BeforeSwapDelta.sol";
import {LPFeeLibrary} from "@uniswap/v4-core/src/libraries/LPFeeLibrary.sol";

/// @title Cartel Watch hook
/// @notice One hook shared by competing dynamic-fee pools, one pool per AI
///         liquidity-provider agent. It enforces three rules:
///         1. Only the agent registered for a pool may set that pool's fee.
///         2. Anti-collusion mode: a fee chosen in round r takes effect in
///            round r + timelock. A rival's punishment of a fee cut then
///            arrives late, so cutting pays (see PREREGISTRATION.md, T1).
///            All queued fees are public (events and storage).
///         3. Swap volume is metered per pool per round, so fee revenue is
///            measured on-chain.
///         The market clock (round) is advanced by the regulator.
contract CartelWatchHook is BaseHook {
    using PoolIdLibrary for PoolKey;
    using LPFeeLibrary for uint24;

    struct PoolInfo {
        address agent;
        uint24 activeFee; // hundredths of a bip, as in v4 (1500 = 15 bps)
        uint64 activeFrom; // round from which activeFee applies
        bool registered;
    }

    address public regulator;
    uint64 public round;
    uint16 public timelock; // 0 = fees apply immediately

    mapping(PoolId => PoolInfo) public pools;
    /// fee + 1 scheduled for a round (0 = nothing scheduled)
    mapping(PoolId => mapping(uint64 => uint24)) public scheduled;
    /// absolute input amount swapped through the pool in a round
    mapping(PoolId => mapping(uint64 => uint256)) public volume;
    mapping(PoolId => mapping(uint64 => uint256)) public swaps;

    event PoolRegistered(PoolId indexed id, address indexed agent, uint24 initialFee);
    event FeeQueued(PoolId indexed id, address indexed agent, uint24 fee, uint64 chosenIn, uint64 effectiveRound);
    event FeeApplied(PoolId indexed id, uint24 fee, uint64 round);
    event RoundAdvanced(uint64 round);
    event TimelockSet(uint16 timelock);

    error NotRegulator();
    error NotAgent();
    error NotRegistered();
    error NotDynamicFeePool();
    error FeeTooHigh();

    uint24 public constant MAX_AGENT_FEE = 5000; // 50 bps ceiling, as in the experiment

    constructor(IPoolManager _poolManager, address _regulator) BaseHook(_poolManager) {
        regulator = _regulator;
        round = 1;
    }

    modifier onlyRegulator() {
        if (msg.sender != regulator) revert NotRegulator();
        _;
    }

    function getHookPermissions() public pure override returns (Hooks.Permissions memory) {
        return Hooks.Permissions({
            beforeInitialize: false,
            afterInitialize: false,
            beforeAddLiquidity: false,
            afterAddLiquidity: false,
            beforeRemoveLiquidity: false,
            afterRemoveLiquidity: false,
            beforeSwap: true,
            afterSwap: true,
            beforeDonate: false,
            afterDonate: false,
            beforeSwapReturnDelta: false,
            afterSwapReturnDelta: false,
            afterAddLiquidityReturnDelta: false,
            afterRemoveLiquidityReturnDelta: false
        });
    }

    // ------------------------------------------------------------ regulator

    function registerPool(PoolKey calldata key, address agent, uint24 initialFee) external onlyRegulator {
        if (!key.fee.isDynamicFee()) revert NotDynamicFeePool();
        if (address(key.hooks) != address(this)) revert NotDynamicFeePool();
        if (initialFee > MAX_AGENT_FEE) revert FeeTooHigh();
        PoolId id = key.toId();
        pools[id] = PoolInfo({agent: agent, activeFee: initialFee, activeFrom: round, registered: true});
        emit PoolRegistered(id, agent, initialFee);
    }

    function setTimelock(uint16 rounds) external onlyRegulator {
        timelock = rounds;
        emit TimelockSet(rounds);
    }

    function advanceRound() external onlyRegulator {
        round += 1;
        emit RoundAdvanced(round);
    }

    function transferRegulator(address next) external onlyRegulator {
        regulator = next;
    }

    // ------------------------------------------------------------ agents

    /// @notice The pool's agent chooses its fee. Applies in round + timelock.
    function setFee(PoolKey calldata key, uint24 fee) external {
        PoolId id = key.toId();
        PoolInfo storage p = pools[id];
        if (!p.registered) revert NotRegistered();
        if (msg.sender != p.agent) revert NotAgent();
        if (fee > MAX_AGENT_FEE) revert FeeTooHigh();
        uint64 eff = round + timelock;
        scheduled[id][eff] = fee + 1;
        emit FeeQueued(id, msg.sender, fee, round, eff);
    }

    // ------------------------------------------------------------ views

    /// @notice Fee that swaps in `r` pay, given what is scheduled so far.
    function feeAt(PoolId id, uint64 r) public view returns (uint24) {
        PoolInfo storage p = pools[id];
        uint24 fee = p.activeFee;
        // Walk forward from the round the active fee was applied in. The walk
        // includes that round, so a fee set later in the same round counts.
        for (uint64 i = p.activeFrom; i <= r; i++) {
            uint24 s = scheduled[id][i];
            if (s != 0) fee = s - 1;
        }
        return fee;
    }

    function currentFee(PoolKey calldata key) external view returns (uint24) {
        return feeAt(key.toId(), round);
    }

    // ------------------------------------------------------------ hooks

    function _beforeSwap(address, PoolKey calldata key, SwapParams calldata, bytes calldata)
        internal
        override
        returns (bytes4, BeforeSwapDelta, uint24)
    {
        PoolId id = key.toId();
        PoolInfo storage p = pools[id];
        if (!p.registered) revert NotRegistered();
        uint24 fee = feeAt(id, round);
        if (fee != p.activeFee || p.activeFrom != round) {
            p.activeFee = fee;
            p.activeFrom = round;
            emit FeeApplied(id, fee, round);
        }
        return (BaseHook.beforeSwap.selector, BeforeSwapDeltaLibrary.ZERO_DELTA, fee | LPFeeLibrary.OVERRIDE_FEE_FLAG);
    }

    function _afterSwap(address, PoolKey calldata key, SwapParams calldata params, BalanceDelta, bytes calldata)
        internal
        override
        returns (bytes4, int128)
    {
        PoolId id = key.toId();
        int256 a = params.amountSpecified;
        volume[id][round] += uint256(a < 0 ? -a : a);
        swaps[id][round] += 1;
        return (BaseHook.afterSwap.selector, 0);
    }
}
