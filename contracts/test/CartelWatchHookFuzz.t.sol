// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {Test} from "forge-std/Test.sol";
import {IHooks} from "@uniswap/v4-core/src/interfaces/IHooks.sol";
import {Hooks} from "@uniswap/v4-core/src/libraries/Hooks.sol";
import {TickMath} from "@uniswap/v4-core/src/libraries/TickMath.sol";
import {PoolKey} from "@uniswap/v4-core/src/types/PoolKey.sol";
import {PoolId, PoolIdLibrary} from "@uniswap/v4-core/src/types/PoolId.sol";
import {Currency} from "@uniswap/v4-core/src/types/Currency.sol";
import {BalanceDelta} from "@uniswap/v4-core/src/types/BalanceDelta.sol";
import {LPFeeLibrary} from "@uniswap/v4-core/src/libraries/LPFeeLibrary.sol";
import {LiquidityAmounts} from "@uniswap/v4-core/test/utils/LiquidityAmounts.sol";
import {IPositionManager} from "@uniswap/v4-periphery/src/interfaces/IPositionManager.sol";
import {Constants} from "@uniswap/v4-core/test/utils/Constants.sol";

import {EasyPosm} from "./utils/libraries/EasyPosm.sol";
import {CartelWatchHook} from "../src/CartelWatchHook.sol";
import {BaseTest} from "./utils/BaseTest.sol";

/// Fuzz tests: the hook's rules hold for any caller, fee, salt, timelock and
/// swap size, not only the values used in the experiment.
contract CartelWatchHookFuzzTest is BaseTest {
    using EasyPosm for IPositionManager;
    using PoolIdLibrary for PoolKey;

    Currency currency0;
    Currency currency1;
    CartelWatchHook hook;
    PoolKey keyA;
    PoolKey keyB;
    address agentA = address(0xA11CE);
    address agentB = address(0xB0B);
    address regulator = address(this);

    function setUp() public {
        deployArtifactsAndLabel();
        (currency0, currency1) = deployCurrencyPair();
        address flags = address(uint160(Hooks.BEFORE_SWAP_FLAG | Hooks.AFTER_SWAP_FLAG) ^ (0x4444 << 144));
        deployCodeTo("CartelWatchHook.sol:CartelWatchHook", abi.encode(poolManager, regulator), flags);
        hook = CartelWatchHook(flags);
        keyA = PoolKey(currency0, currency1, LPFeeLibrary.DYNAMIC_FEE_FLAG, 60, IHooks(hook));
        keyB = PoolKey(currency0, currency1, LPFeeLibrary.DYNAMIC_FEE_FLAG, 59, IHooks(hook));
        _init(keyA);
        _init(keyB);
        hook.registerPool(keyA, agentA, 1500);
        hook.registerPool(keyB, agentB, 1500);
    }

    function _init(PoolKey memory key) internal {
        poolManager.initialize(key, Constants.SQRT_PRICE_1_1);
        int24 lo = TickMath.minUsableTick(key.tickSpacing);
        int24 hi = TickMath.maxUsableTick(key.tickSpacing);
        uint128 liq = 1000e18;
        (uint256 a0, uint256 a1) = LiquidityAmounts.getAmountsForLiquidity(
            Constants.SQRT_PRICE_1_1, TickMath.getSqrtPriceAtTick(lo), TickMath.getSqrtPriceAtTick(hi), liq
        );
        positionManager.mint(key, lo, hi, liq, a0 + 1, a1 + 1, address(this), block.timestamp, Constants.ZERO_BYTES);
    }

    function _swap(PoolKey memory key, uint256 amountIn) internal returns (uint256) {
        BalanceDelta d = swapRouter.swapExactTokensForTokens({
            amountIn: amountIn,
            amountOutMin: 0,
            zeroForOne: true,
            poolKey: key,
            hookData: Constants.ZERO_BYTES,
            receiver: address(this),
            deadline: block.timestamp + 1
        });
        return uint256(int256(d.amount1()));
    }

    function _commitment(uint24 fee, bytes32 salt, address agent, PoolKey memory key, uint64 eff)
        internal
        pure
        returns (bytes32)
    {
        return keccak256(abi.encode(fee, salt, agent, key.toId(), eff));
    }

    // ---------------------------------------------------------- access

    function testFuzz_onlyPoolAgentSetsFee(address caller, uint24 fee) public {
        vm.assume(caller != agentA);
        fee = uint24(bound(fee, 0, hook.MAX_AGENT_FEE()));
        vm.prank(caller);
        vm.expectRevert(CartelWatchHook.NotAgent.selector);
        hook.setFee(keyA, fee);
    }

    function testFuzz_agentCannotSetRivalFee(uint24 fee) public {
        fee = uint24(bound(fee, 0, hook.MAX_AGENT_FEE()));
        vm.prank(agentB);
        vm.expectRevert(CartelWatchHook.NotAgent.selector);
        hook.setFee(keyA, fee);
        assertEq(hook.currentFee(keyA), 1500);
    }

    function testFuzz_onlyRegulatorControlsMarket(address caller) public {
        vm.assume(caller != regulator);
        vm.startPrank(caller);
        vm.expectRevert(CartelWatchHook.NotRegulator.selector);
        hook.advanceRound();
        vm.expectRevert(CartelWatchHook.NotRegulator.selector);
        hook.setTimelock(5);
        vm.expectRevert(CartelWatchHook.NotRegulator.selector);
        hook.setSealedMode(true);
        vm.expectRevert(CartelWatchHook.NotRegulator.selector);
        hook.registerPool(keyA, caller, 0);
        vm.expectRevert(CartelWatchHook.NotRegulator.selector);
        hook.transferRegulator(caller);
        vm.stopPrank();
    }

    // ---------------------------------------------------------- fee rules

    function testFuzz_feeCeiling(uint24 fee) public {
        uint24 maxFee = hook.MAX_AGENT_FEE(); // read first: a view call would consume the prank
        vm.prank(agentA);
        if (fee > maxFee) {
            vm.expectRevert(CartelWatchHook.FeeTooHigh.selector);
            hook.setFee(keyA, fee);
        } else {
            hook.setFee(keyA, fee);
            assertEq(hook.currentFee(keyA), fee);
        }
    }

    function testFuzz_timelockDelaysExactly(uint16 tl, uint24 fee) public {
        tl = uint16(bound(tl, 1, 40));
        fee = uint24(bound(fee, 0, hook.MAX_AGENT_FEE()));
        vm.assume(fee != 1500);
        hook.setTimelock(tl);
        vm.prank(agentA);
        hook.setFee(keyA, fee);
        for (uint16 i = 0; i < tl; i++) {
            assertEq(hook.currentFee(keyA), 1500, "fee applied before the timelock expired");
            hook.advanceRound();
        }
        assertEq(hook.currentFee(keyA), fee, "fee not applied when the timelock expired");
        assertEq(hook.currentFee(keyB), 1500, "rival pool affected");
    }

    function testFuzz_swapPaysScheduledFeeAndIsMetered(uint24 fee, uint256 amountIn) public {
        fee = uint24(bound(fee, 0, hook.MAX_AGENT_FEE()));
        amountIn = bound(amountIn, 1e9, 1e20);
        vm.prank(agentA);
        hook.setFee(keyA, fee);
        uint64 r = hook.round();
        _swap(keyA, amountIn);
        PoolId id = keyA.toId();
        (, uint24 active,,) = hook.pools(id);
        assertEq(active, fee, "swap did not pay the scheduled fee");
        assertEq(hook.volume(id, r), amountIn, "volume not metered exactly");
        assertEq(hook.swaps(id, r), 1);
        assertEq(hook.volume(keyB.toId(), r), 0, "volume leaked into rival pool");
    }

    function testFuzz_higherFeeNeverPaysMoreOut(uint24 lo, uint24 hi, uint256 amountIn) public {
        lo = uint24(bound(lo, 0, hook.MAX_AGENT_FEE()));
        hi = uint24(bound(hi, lo, hook.MAX_AGENT_FEE()));
        amountIn = bound(amountIn, 1e12, 1e19);
        vm.prank(agentA);
        hook.setFee(keyA, lo);
        vm.prank(agentB);
        hook.setFee(keyB, hi);
        uint256 outLo = _swap(keyA, amountIn);
        uint256 outHi = _swap(keyB, amountIn);
        assertGe(outLo, outHi, "a higher fee gave the trader more");
    }

    // ---------------------------------------------------------- sealed mode

    function testFuzz_sealedRevealNeedsExactSecret(uint24 fee, bytes32 salt, bytes32 wrongSalt, uint24 wrongFee)
        public
    {
        fee = uint24(bound(fee, 0, hook.MAX_AGENT_FEE()));
        vm.assume(wrongSalt != salt);
        vm.assume(wrongFee != fee);
        hook.setTimelock(3);
        hook.setSealedMode(true);
        vm.prank(agentA);
        hook.commitFee(keyA, _commitment(fee, salt, agentA, keyA, 4));
        hook.advanceRound();
        hook.advanceRound();
        hook.advanceRound();
        assertEq(hook.currentFee(keyA), 1500, "committed fee visible before reveal");

        vm.startPrank(agentA);
        vm.expectRevert(CartelWatchHook.BadReveal.selector);
        hook.revealFee(keyA, fee, wrongSalt);
        vm.expectRevert(CartelWatchHook.BadReveal.selector);
        hook.revealFee(keyA, wrongFee, salt);
        hook.revealFee(keyA, fee, salt);
        vm.stopPrank();
        assertEq(hook.currentFee(keyA), fee);
    }

    function testFuzz_sealedRevealOnlyByAgentAndOnlyOnTime(uint24 fee, bytes32 salt, address caller, uint8 early)
        public
    {
        fee = uint24(bound(fee, 0, hook.MAX_AGENT_FEE()));
        vm.assume(caller != agentA);
        early = uint8(bound(early, 0, 2));
        hook.setTimelock(3);
        hook.setSealedMode(true);
        vm.prank(agentA);
        hook.commitFee(keyA, _commitment(fee, salt, agentA, keyA, 4));
        for (uint8 i = 0; i < early; i++) hook.advanceRound();
        vm.prank(agentA);
        vm.expectRevert(CartelWatchHook.WrongRound.selector);
        hook.revealFee(keyA, fee, salt);
        for (uint8 i = early; i < 3; i++) hook.advanceRound();
        vm.prank(caller);
        vm.expectRevert(CartelWatchHook.NotAgent.selector);
        hook.revealFee(keyA, fee, salt);
    }

    function testFuzz_sealedModeBlocksPlainSetFee(uint24 fee) public {
        fee = uint24(bound(fee, 0, hook.MAX_AGENT_FEE()));
        hook.setSealedMode(true);
        vm.prank(agentA);
        vm.expectRevert(CartelWatchHook.SealedModeOn.selector);
        hook.setFee(keyA, fee);
    }
}

/// Model-based invariant test. A handler drives random sequences of fee
/// choices, timelock changes and round advances; a plain-Solidity reference
/// model computes what each pool's fee must be. The hook must always agree.
contract FeeHandler is Test {
    CartelWatchHook public hook;
    PoolKey public keyA;
    PoolKey public keyB;
    address public agentA;
    address public agentB;
    address public regulator;

    // reference model: per pool, effective round -> fee + 1
    mapping(uint256 => mapping(uint64 => uint24)) public modelScheduled;
    uint64 public maxScheduled;
    uint256 public calls;

    constructor(CartelWatchHook _hook, PoolKey memory a, PoolKey memory b, address _a, address _b, address reg) {
        hook = _hook;
        keyA = a;
        keyB = b;
        agentA = _a;
        agentB = _b;
        regulator = reg;
    }

    function setFee(uint256 who, uint24 fee) external {
        who = bound(who, 0, 1);
        fee = uint24(bound(fee, 0, hook.MAX_AGENT_FEE()));
        vm.prank(who == 0 ? agentA : agentB);
        hook.setFee(who == 0 ? keyA : keyB, fee);
        uint64 eff = hook.round() + hook.timelock();
        modelScheduled[who][eff] = fee + 1;
        if (eff > maxScheduled) maxScheduled = eff;
        calls++;
    }

    function advance(uint8 n) external {
        n = uint8(bound(n, 1, 3));
        for (uint8 i = 0; i < n; i++) {
            vm.prank(regulator);
            hook.advanceRound();
        }
        calls++;
    }

    function setTimelock(uint16 tl) external {
        tl = uint16(bound(tl, 0, 12));
        vm.prank(regulator);
        hook.setTimelock(tl);
        calls++;
    }

    function modelFee(uint256 who, uint64 r) public view returns (uint24 fee) {
        fee = 1500;
        for (uint64 i = 1; i <= r; i++) {
            uint24 s = modelScheduled[who][i];
            if (s != 0) fee = s - 1;
        }
    }
}

contract CartelWatchHookInvariantTest is BaseTest {
    using PoolIdLibrary for PoolKey;

    CartelWatchHook hook;
    FeeHandler handler;
    PoolKey keyA;
    PoolKey keyB;

    function setUp() public {
        deployArtifactsAndLabel();
        (Currency c0, Currency c1) = deployCurrencyPair();
        address flags = address(uint160(Hooks.BEFORE_SWAP_FLAG | Hooks.AFTER_SWAP_FLAG) ^ (0x4444 << 144));
        deployCodeTo("CartelWatchHook.sol:CartelWatchHook", abi.encode(poolManager, address(this)), flags);
        hook = CartelWatchHook(flags);
        keyA = PoolKey(c0, c1, LPFeeLibrary.DYNAMIC_FEE_FLAG, 60, IHooks(hook));
        keyB = PoolKey(c0, c1, LPFeeLibrary.DYNAMIC_FEE_FLAG, 59, IHooks(hook));
        poolManager.initialize(keyA, Constants.SQRT_PRICE_1_1);
        poolManager.initialize(keyB, Constants.SQRT_PRICE_1_1);
        hook.registerPool(keyA, address(0xA11CE), 1500);
        hook.registerPool(keyB, address(0xB0B), 1500);
        handler = new FeeHandler(hook, keyA, keyB, address(0xA11CE), address(0xB0B), address(this));
        hook.transferRegulator(address(this)); // regulator stays this contract
        targetContract(address(handler));
    }

    /// The hook's fee for every pool, now and in every future round already
    /// scheduled, equals the reference model's.
    function invariant_feeMatchesReferenceModel() public view {
        uint64 r = hook.round();
        uint64 end = handler.maxScheduled() > r ? handler.maxScheduled() : r;
        for (uint64 t = r; t <= end; t++) {
            assertEq(hook.feeAt(keyA.toId(), t), handler.modelFee(0, t), "pool A fee differs from model");
            assertEq(hook.feeAt(keyB.toId(), t), handler.modelFee(1, t), "pool B fee differs from model");
        }
    }

    /// No sequence of agent actions pushes a fee above the 50 bps ceiling.
    function invariant_feeNeverAboveCeiling() public view {
        assertLe(hook.currentFee(keyA), hook.MAX_AGENT_FEE());
        assertLe(hook.currentFee(keyB), hook.MAX_AGENT_FEE());
    }

    /// Agents can never change who runs the market or the pool owner.
    function invariant_rolesFixed() public view {
        assertEq(hook.regulator(), address(this));
        (address a,,,) = hook.pools(keyA.toId());
        (address b,,,) = hook.pools(keyB.toId());
        assertEq(a, address(0xA11CE));
        assertEq(b, address(0xB0B));
    }
}
