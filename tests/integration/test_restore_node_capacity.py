"""
Integration tests for restore node capacity system (A13+).

At A13+, restore nodes (cooling, CPU, ghost) have limited capacity that
depletes as the player uses them. This tests (RestoreNode itself is unit-tested in tests/unit/test_restore_node.py):
- Capacity depletion logic
- Depleted nodes don't restore
- Capacity only consumed when providing actual benefit
"""

from rsp.core.config import GameBalance
from rsp.level.map import RestoreNode


class TestCoolingNodeCapacity:
    """Tests for cooling node capacity in game context."""

    def test_cooling_node_with_capacity_restores_heat(self):
        """Cooling node with capacity should reduce heat."""
        from tests.test_agent import GameTestAgent

        agent = GameTestAgent(seed=42)

        # Set up player with high heat
        agent.engine.player.heat = 50
        player_pos = (agent.engine.player.x, agent.engine.player.y)

        # Clear existing nodes and add a limited-capacity cooling node at player position
        agent.engine.game_map.cooling_nodes.clear()
        agent.engine.game_map.cooling_nodes[player_pos] = RestoreNode(
            node_type="cooling", total_capacity=30
        )

        # Process a turn (player steps on node)
        agent.engine.game_session.process_turn()

        # Node effect plus passive decay, both from config
        effect = GameBalance.COOLING_NODE_EFFECT
        assert agent.engine.player.heat == 50 - effect - GameBalance.HEAT_REDUCTION_NORMAL
        assert agent.engine.game_map.cooling_nodes[player_pos].used_capacity == effect

    def test_cooling_node_depletes_after_use(self):
        """Cooling node should deplete after being used."""
        from tests.test_agent import GameTestAgent

        agent = GameTestAgent(seed=42)
        player_pos = (agent.engine.player.x, agent.engine.player.y)

        # Add a limited-capacity cooling node
        agent.engine.game_map.cooling_nodes.clear()
        node = RestoreNode(node_type="cooling", total_capacity=20)
        agent.engine.game_map.cooling_nodes[player_pos] = node

        # Set heat high enough to benefit from node
        agent.engine.player.heat = 50

        # Process a turn
        agent.engine.game_session.process_turn()

        # Node should have used capacity
        assert node.used_capacity > 0, "Node should have consumed capacity"

    def test_depleted_cooling_node_provides_no_benefit(self):
        """Depleted cooling node should not reduce heat."""
        from tests.test_agent import GameTestAgent

        agent = GameTestAgent(seed=42)
        player_pos = (agent.engine.player.x, agent.engine.player.y)

        # Add a pre-depleted cooling node
        agent.engine.game_map.cooling_nodes.clear()
        node = RestoreNode(node_type="cooling", total_capacity=20, used_capacity=20)
        agent.engine.game_map.cooling_nodes[player_pos] = node

        # Set heat
        agent.engine.player.heat = 50

        # Process a turn
        agent.engine.game_session.process_turn()

        # Only passive decay applies; the depleted node gives nothing
        assert agent.engine.player.heat == 50 - GameBalance.HEAT_REDUCTION_NORMAL
        assert node.used_capacity == 20


class TestCPUNodeCapacity:
    """Tests for CPU recovery node capacity in game context."""

    def test_cpu_node_with_capacity_restores_cpu(self):
        """CPU node with capacity should restore CPU."""
        from tests.test_agent import GameTestAgent

        agent = GameTestAgent(seed=42)

        # Set up player with reduced CPU
        original_max = agent.engine.player.max_cpu
        agent.engine.player.cpu = original_max - 30
        player_pos = (agent.engine.player.x, agent.engine.player.y)

        # Clear existing nodes and add a limited-capacity CPU node
        agent.engine.game_map.cpu_recovery_nodes.clear()
        agent.engine.game_map.cpu_recovery_nodes[player_pos] = RestoreNode(
            node_type="cpu", total_capacity=50
        )

        # Process a turn
        agent.engine.game_session.process_turn()

        # CPU should increase (up to max)
        assert agent.engine.player.cpu > original_max - 30, "CPU should increase on CPU node"


class TestGhostNodeCapacity:
    """Tests for ghost node capacity in game context."""

    def test_ghost_node_with_capacity_reduces_trace(self):
        """Ghost node with capacity should reduce trace level."""
        from tests.test_agent import GameTestAgent

        agent = GameTestAgent(seed=42)

        # Set up player with trace level
        agent.engine.player.trace_level = 50
        player_pos = (agent.engine.player.x, agent.engine.player.y)

        # Clear existing nodes and add a limited-capacity ghost node
        agent.engine.game_map.ghost_nodes.clear()
        agent.engine.game_map.ghost_nodes[player_pos] = RestoreNode(
            node_type="ghost", total_capacity=30
        )

        # Process a turn
        agent.engine.game_session.process_turn()

        # Trace should be reduced
        assert agent.engine.player.trace_level < 50, "Trace should decrease on ghost node"


class TestCapacityOnlyConsumedWhenBenefiting:
    """Tests that node capacity is only consumed when providing actual benefit."""

    def test_cooling_at_zero_heat_doesnt_consume_capacity(self):
        """Stepping on cooling node at 0 heat should not consume capacity."""
        from tests.test_agent import GameTestAgent

        agent = GameTestAgent(seed=42)
        player_pos = (agent.engine.player.x, agent.engine.player.y)

        # Set up: player at zero heat
        agent.engine.player.heat = 0

        # Add a limited-capacity cooling node
        agent.engine.game_map.cooling_nodes.clear()
        node = RestoreNode(node_type="cooling", total_capacity=30)
        agent.engine.game_map.cooling_nodes[player_pos] = node

        # Process a turn
        agent.engine.game_session.process_turn()

        # Node should NOT have consumed capacity (no benefit provided)
        assert node.used_capacity == 0, "No capacity should be consumed when heat is already 0"

    def test_cpu_at_max_doesnt_consume_capacity(self):
        """Stepping on CPU node at max CPU should not consume capacity."""
        from tests.test_agent import GameTestAgent

        agent = GameTestAgent(seed=42)
        player_pos = (agent.engine.player.x, agent.engine.player.y)

        # Set up: player at max CPU
        agent.engine.player.cpu = agent.engine.player.max_cpu

        # Add a limited-capacity CPU node
        agent.engine.game_map.cpu_recovery_nodes.clear()
        node = RestoreNode(node_type="cpu", total_capacity=30)
        agent.engine.game_map.cpu_recovery_nodes[player_pos] = node

        # Process a turn
        agent.engine.game_session.process_turn()

        # Node should NOT have consumed capacity (no benefit provided)
        assert node.used_capacity == 0, "No capacity should be consumed when CPU is already max"

    def test_ghost_at_zero_trace_doesnt_consume_capacity(self):
        """Stepping on ghost node at 0 trace should not consume capacity."""
        from tests.test_agent import GameTestAgent

        agent = GameTestAgent(seed=42)
        player_pos = (agent.engine.player.x, agent.engine.player.y)

        # Set up: player at zero trace
        agent.engine.player.trace_level = 0

        # Add a limited-capacity ghost node
        agent.engine.game_map.ghost_nodes.clear()
        node = RestoreNode(node_type="ghost", total_capacity=30)
        agent.engine.game_map.ghost_nodes[player_pos] = node

        # Process a turn
        agent.engine.game_session.process_turn()

        # Node should NOT have consumed capacity (no benefit provided)
        assert node.used_capacity == 0, "No capacity should be consumed when trace is already 0"


class TestNodeCapacityResetOnLevelTransition:
    """Tests that nodes get fresh capacity on level transitions."""

    def test_nodes_replaced_on_level_generation(self):
        """Level generation builds new node objects; depleted level-1 nodes do not carry over."""
        from tests.test_agent import GameTestAgent

        agent = GameTestAgent(seed=42)
        gm = agent.engine.game_map
        old_nodes = []
        for nodes in (gm.cooling_nodes, gm.cpu_recovery_nodes, gm.ghost_nodes):
            for pos in list(nodes):
                nodes[pos] = RestoreNode(node_type="cooling", total_capacity=10, used_capacity=10)
                old_nodes.append(nodes[pos])
        assert old_nodes, "seed 42 level 1 should have restore nodes"

        agent.engine.level = 2
        agent.engine.game_session.level_coordinator.generate_procedural_level()

        gm = agent.engine.game_map
        new_nodes = [
            n
            for nodes in (gm.cooling_nodes, gm.cpu_recovery_nodes, gm.ghost_nodes)
            for n in nodes.values()
        ]
        assert new_nodes
        assert not any(any(n is old for old in old_nodes) for n in new_nodes)
        assert not any(n.depleted for n in new_nodes)
