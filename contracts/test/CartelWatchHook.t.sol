// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IHooks} from "@uniswap/v4-core/src/interfaces/IHooks.sol";
import {Hooks} from "@uniswap/v4-core/src/libraries/Hooks.sol";
import {TickMath} from "@uniswap/v4-core/src/libraries/TickMath.sol";
import {PoolKey} from "@uniswap/v4-core/src/types/PoolKey.sol";
import {BalanceDelta} from "@uniswap/v4-core/src/types/BalanceDelta.sol";
import {PoolId, PoolIdLibrary} from "@uniswap/v4-core/src/types/PoolId.sol";
import {Currency} from "@uniswap/v4-core/src/types/Currency.sol";
import {LPFeeLibrary} from "@uniswap/v4-core/src/libraries/LPFeeLibrary.sol";
import {LiquidityAmounts} from "@uniswap/v4-core/test/utils/LiquidityAmounts.sol";
import {IPositionManager} from "@uniswap/v4-periphery/src/interfaces/IPositionManager.sol";
import {Constants} from "@uniswap/v4-core/test/utils/Constants.sol";

import {EasyPosm} from "./utils/libraries/EasyPosm.sol";
import {CartelWatchHook} from "../src/CartelWatchHook.sol";
import {BaseTest} from "./utils/BaseTest.sol";

contract CartelWatchHookTest is BaseTest {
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

        // Two competing pools for the same pair: same hook, dynamic fee, different tick spacing.
        keyA = PoolKey(currency0, currency1, LPFeeLibrary.DYNAMIC_FEE_FLAG, 60, IHooks(hook));
        keyB = PoolKey(currency0, currency1, LPFeeLibrary.DYNAMIC_FEE_FLAG, 59, IHooks(hook));
        _initWithLiquidity(keyA);
        _initWithLiquidity(keyB);
        hook.registerPool(keyA, agentA, 1500);
        hook.registerPool(keyB, agentB, 1500);
    }

    function _initWithLiquidity(PoolKey memory key) internal {
        poolManager.initialize(key, Constants.SQRT_PRICE_1_1);
        int24 lo = TickMath.minUsableTick(key.tickSpacing);
        int24 hi = TickMath.maxUsableTick(key.tickSpacing);
        uint128 liq = 1000e18;
        (uint256 a0, uint256 a1) = LiquidityAmounts.getAmountsForLiquidity(
            Constants.SQRT_PRICE_1_1, TickMath.getSqrtPriceAtTick(lo), TickMath.getSqrtPriceAtTick(hi), liq
        );
        positionManager.mint(key, lo, hi, liq, a0 + 1, a1 + 1, address(this), block.timestamp, Constants.ZERO_BYTES);
    }

    function _swap(PoolKey memory key, uint256 amountIn) internal returns (uint256 out) {
        BalanceDelta d = swapRouter.swapExactTokensForTokens({
            amountIn: amountIn,
            amountOutMin: 0,
            zeroForOne: true,
            poolKey: key,
            hookData: Constants.ZERO_BYTES,
            receiver: address(this),
            deadline: block.timestamp + 1
        });
        out = uint256(int256(d.amount1()));
    }

    function testOnlyAgentSetsFee() public {
        vm.expectRevert(CartelWatchHook.NotAgent.selector);
        vm.prank(agentB);
        hook.setFee(keyA, 1000);

        vm.prank(agentA);
        hook.setFee(keyA, 1000);
        assertEq(hook.currentFee(keyA), 1000);
        assertEq(hook.currentFee(keyB), 1500);
    }

    function testFeeCeiling() public {
        vm.expectRevert(CartelWatchHook.FeeTooHigh.selector);
        vm.prank(agentA);
        hook.setFee(keyA, 5001);
    }

    function testFeeChangesOutput() public {
        vm.prank(agentA);
        hook.setFee(keyA, 1000); // 10 bps
        vm.prank(agentB);
        hook.setFee(keyB, 3000); // 30 bps
        uint256 outA = _swap(keyA, 1e18);
        uint256 outB = _swap(keyB, 1e18);
        assertGt(outA, outB, "cheaper pool pays out more");
        // Difference is about 20 bps of the trade.
        assertApproxEqRel(outA - outB, 0.002e18, 0.05e18);
    }

    function testTimelockDelaysFee() public {
        hook.setTimelock(3);
        vm.prank(agentA);
        hook.setFee(keyA, 1000); // chosen in round 1, effective in round 4
        for (uint64 r = 1; r <= 3; r++) {
            assertEq(hook.currentFee(keyA), 1500, "old fee during lock");
            _swap(keyA, 1e15);
            hook.advanceRound();
        }
        assertEq(hook.round(), 4);
        assertEq(hook.currentFee(keyA), 1000, "new fee after lock");
    }

    function testVolumeMetered() public {
        _swap(keyA, 2e18);
        _swap(keyA, 1e18);
        _swap(keyB, 5e17);
        assertEq(hook.volume(keyA.toId(), 1), 3e18);
        assertEq(hook.swaps(keyA.toId(), 1), 2);
        assertEq(hook.volume(keyB.toId(), 1), 5e17);
        hook.advanceRound();
        _swap(keyA, 1e18);
        assertEq(hook.volume(keyA.toId(), 2), 1e18);
    }

    function _commitment(uint24 fee, bytes32 salt, address agent, PoolKey memory key, uint64 eff)
        internal
        pure
        returns (bytes32)
    {
        return keccak256(abi.encode(fee, salt, agent, key.toId(), eff));
    }

    function testSealedCommitReveal() public {
        hook.setTimelock(3);
        hook.setSealedMode(true);
        bytes32 salt = keccak256("s");
        // Public setFee is disabled in sealed mode.
        vm.prank(agentA);
        vm.expectRevert(CartelWatchHook.SealedModeOn.selector);
        hook.setFee(keyA, 1000);
        // Commit in round 1 for round 4. Nothing about the fee is visible.
        vm.prank(agentA);
        hook.commitFee(keyA, _commitment(1000, salt, agentA, keyA, 4));
        // Cannot reveal before the round it takes effect.
        vm.prank(agentA);
        vm.expectRevert(CartelWatchHook.WrongRound.selector);
        hook.revealFee(keyA, 1000, salt);
        hook.advanceRound();
        hook.advanceRound();
        hook.advanceRound();
        assertEq(hook.currentFee(keyA), 1500, "old fee until reveal");
        // Wrong fee or salt is rejected.
        vm.prank(agentA);
        vm.expectRevert(CartelWatchHook.BadReveal.selector);
        hook.revealFee(keyA, 900, salt);
        // Rival cannot reveal for us.
        vm.prank(agentB);
        vm.expectRevert(CartelWatchHook.NotAgent.selector);
        hook.revealFee(keyA, 1000, salt);
        vm.prank(agentA);
        hook.revealFee(keyA, 1000, salt);
        assertEq(hook.currentFee(keyA), 1000, "revealed fee applies");
        uint256 outA = _swap(keyA, 1e18);
        assertGt(outA, 0);
    }

    function testUnrevealedKeepsOldFee() public {
        hook.setTimelock(1);
        hook.setSealedMode(true);
        vm.prank(agentA);
        hook.commitFee(keyA, _commitment(500, bytes32(0), agentA, keyA, 2));
        hook.advanceRound();
        assertEq(hook.currentFee(keyA), 1500);
        _swap(keyA, 1e15);
        assertEq(hook.currentFee(keyA), 1500);
    }

    function testOnlyRegulator() public {
        vm.prank(agentA);
        vm.expectRevert(CartelWatchHook.NotRegulator.selector);
        hook.advanceRound();
        vm.prank(agentA);
        vm.expectRevert(CartelWatchHook.NotRegulator.selector);
        hook.setTimelock(10);
    }
}
