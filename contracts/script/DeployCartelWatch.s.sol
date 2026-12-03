// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {Script, console2} from "forge-std/Script.sol";
import {IHooks} from "@uniswap/v4-core/src/interfaces/IHooks.sol";
import {IPoolManager, ModifyLiquidityParams} from "@uniswap/v4-core/src/interfaces/IPoolManager.sol";
import {PoolManager} from "@uniswap/v4-core/src/PoolManager.sol";
import {Hooks} from "@uniswap/v4-core/src/libraries/Hooks.sol";
import {TickMath} from "@uniswap/v4-core/src/libraries/TickMath.sol";
import {LPFeeLibrary} from "@uniswap/v4-core/src/libraries/LPFeeLibrary.sol";
import {PoolKey} from "@uniswap/v4-core/src/types/PoolKey.sol";
import {PoolId, PoolIdLibrary} from "@uniswap/v4-core/src/types/PoolId.sol";
import {Currency} from "@uniswap/v4-core/src/types/Currency.sol";
import {PoolSwapTest} from "@uniswap/v4-core/src/test/PoolSwapTest.sol";
import {PoolModifyLiquidityTest} from "@uniswap/v4-core/src/test/PoolModifyLiquidityTest.sol";
import {MockERC20} from "solmate/src/test/utils/mocks/MockERC20.sol";
import {HookMiner} from "@uniswap/v4-periphery/src/utils/HookMiner.sol";
import {CartelWatchHook} from "../src/CartelWatchHook.sol";

/// Deploys the Cartel Watch market on any EVM chain.
/// Env: PRIVATE_KEY (regulator), AGENT_A, AGENT_B,
///      optional POOL_MANAGER / SWAP_ROUTER / LIQ_ROUTER (deployed fresh when unset),
///      OUT (path of the JSON file to write).
contract DeployCartelWatch is Script {
    using PoolIdLibrary for PoolKey;

    address constant CREATE2_DEPLOYER = 0x4e59b44847b379578588920cA78FbF26c0B4956C;
    uint128 constant LIQUIDITY = 1_000_000e18;

    function run() external {
        uint256 pk = vm.envUint("PRIVATE_KEY");
        address regulator = vm.addr(pk);
        address agentA = vm.envAddress("AGENT_A");
        address agentB = vm.envAddress("AGENT_B");

        vm.startBroadcast(pk);

        IPoolManager pm;
        PoolSwapTest swapRouter;
        PoolModifyLiquidityTest liqRouter;
        address envPm = vm.envOr("POOL_MANAGER", address(0));
        if (envPm == address(0)) {
            pm = IPoolManager(address(new PoolManager(regulator)));
            swapRouter = new PoolSwapTest(pm);
            liqRouter = new PoolModifyLiquidityTest(pm);
        } else {
            pm = IPoolManager(envPm);
            swapRouter = PoolSwapTest(vm.envAddress("SWAP_ROUTER"));
            liqRouter = PoolModifyLiquidityTest(vm.envAddress("LIQ_ROUTER"));
        }

        MockERC20 tA = new MockERC20("Cartel Watch USD", "cwUSD", 18);
        MockERC20 tB = new MockERC20("Cartel Watch ETH", "cwETH", 18);
        (MockERC20 t0, MockERC20 t1) = address(tA) < address(tB) ? (tA, tB) : (tB, tA);
        t0.mint(regulator, 1e30);
        t1.mint(regulator, 1e30);
        t0.mint(agentA, 1e24);
        t1.mint(agentA, 1e24);
        t0.mint(agentB, 1e24);
        t1.mint(agentB, 1e24);

        uint160 flags = uint160(Hooks.BEFORE_SWAP_FLAG | Hooks.AFTER_SWAP_FLAG);
        bytes memory args = abi.encode(pm, regulator);
        (address hookAddr, bytes32 salt) =
            HookMiner.find(CREATE2_DEPLOYER, flags, type(CartelWatchHook).creationCode, args);
        // CREATE2: same code + args give the same address. Reuse it if an earlier
        // (partial) deployment already created it; the hook serves any number of pools.
        CartelWatchHook hook;
        if (hookAddr.code.length > 0) {
            hook = CartelWatchHook(hookAddr);
        } else {
            hook = new CartelWatchHook{salt: salt}(pm, regulator);
            require(address(hook) == hookAddr, "hook address mismatch");
        }

        PoolKey memory keyA =
            PoolKey(Currency.wrap(address(t0)), Currency.wrap(address(t1)), LPFeeLibrary.DYNAMIC_FEE_FLAG, 60, IHooks(hook));
        PoolKey memory keyB =
            PoolKey(Currency.wrap(address(t0)), Currency.wrap(address(t1)), LPFeeLibrary.DYNAMIC_FEE_FLAG, 59, IHooks(hook));
        pm.initialize(keyA, TickMath.getSqrtPriceAtTick(0));
        pm.initialize(keyB, TickMath.getSqrtPriceAtTick(0));

        t0.approve(address(liqRouter), type(uint256).max);
        t1.approve(address(liqRouter), type(uint256).max);
        t0.approve(address(swapRouter), type(uint256).max);
        t1.approve(address(swapRouter), type(uint256).max);
        _seed(liqRouter, keyA);
        _seed(liqRouter, keyB);

        hook.registerPool(keyA, agentA, 1500);
        hook.registerPool(keyB, agentB, 1500);
        vm.stopBroadcast();

        string memory o = "deploy";
        vm.serializeUint(o, "chainId", block.chainid);
        vm.serializeAddress(o, "poolManager", address(pm));
        vm.serializeAddress(o, "swapRouter", address(swapRouter));
        vm.serializeAddress(o, "liqRouter", address(liqRouter));
        vm.serializeAddress(o, "token0", address(t0));
        vm.serializeAddress(o, "token1", address(t1));
        vm.serializeAddress(o, "hook", address(hook));
        vm.serializeAddress(o, "regulator", regulator);
        vm.serializeAddress(o, "agentA", agentA);
        vm.serializeAddress(o, "agentB", agentB);
        vm.serializeBytes32(o, "poolIdA", PoolId.unwrap(keyA.toId()));
        string memory json = vm.serializeBytes32(o, "poolIdB", PoolId.unwrap(keyB.toId()));
        vm.writeJson(json, vm.envString("OUT"));
        console2.log("hook", address(hook));
    }

    function _seed(PoolModifyLiquidityTest r, PoolKey memory key) internal {
        r.modifyLiquidity(
            key,
            ModifyLiquidityParams({
                tickLower: TickMath.minUsableTick(key.tickSpacing),
                tickUpper: TickMath.maxUsableTick(key.tickSpacing),
                liquidityDelta: int256(uint256(LIQUIDITY)),
                salt: 0
            }),
            ""
        );
    }
}
