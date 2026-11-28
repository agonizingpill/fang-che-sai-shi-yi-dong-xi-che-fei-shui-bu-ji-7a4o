"""Two-sided assignment used when weighing tickets have lost their bay number.

The rule is lexicographic:

1. match as many tickets as possible;
2. among those, minimise the sum of ``distance / cutoff`` scores;
3. when several optimal assignments tie, only tickets that receive the same
   bay in *every* optimal assignment may be posted.  Everything else is
   ambiguous and must be claimed by a reviewer.

The graphs here are small (one batch), so a straightforward successive
shortest augmenting path min-cost flow is enough and keeps the code portable
across the SQL databases used by the project.
"""

from collections import deque

EPS = 1e-9


class _Edge:
    __slots__ = ('to', 'rev', 'cap', 'cost')

    def __init__(self, to, rev, cap, cost):
        self.to = to
        self.rev = rev
        self.cap = cap
        self.cost = cost


def _add(graph, source, target, cap, cost):
    graph[source].append(_Edge(target, len(graph[target]), cap, cost))
    graph[target].append(_Edge(source, len(graph[source]) - 1, 0, -cost))


def _min_cost_flow(tickets, bays, scores, max_flow=None):
    """Return ``(flow, cost)`` for a minimum-cost matching of at most ``max_flow``.

    ``scores`` maps ``(ticket, bay)`` to a non-negative cost.  Only pairs that
    are present in ``scores`` are allowed; the score itself already encodes the
    "over the cutoff is not assignable" rule.  Without ``max_flow`` the flow is
    maximum (the usual max-cardinality / min-cost result).
    """
    ticket_count = len(tickets)
    bay_count = len(bays)
    source = 0
    sink = ticket_count + bay_count + 1
    graph = [[] for _ in range(sink + 1)]

    for index in range(ticket_count):
        _add(graph, source, 1 + index, 1, 0.0)
    for index in range(bay_count):
        _add(graph, 1 + ticket_count + index, sink, 1, 0.0)
    for ticket_index, ticket in enumerate(tickets):
        for bay_index, bay in enumerate(bays):
            cost = scores.get((ticket, bay))
            if cost is not None:
                _add(graph, 1 + ticket_index, 1 + ticket_count + bay_index, 1, float(cost))

    flow = 0
    total = 0.0
    limit = float('inf') if max_flow is None else max_flow
    while flow < limit:
        distance = [float('inf')] * len(graph)
        previous_node = [-1] * len(graph)
        previous_edge = [-1] * len(graph)
        in_queue = [False] * len(graph)
        distance[source] = 0.0
        queue = deque([source])
        in_queue[source] = True
        # SPFA handles the negative residual edges created by augmentation.
        while queue:
            node = queue.popleft()
            in_queue[node] = False
            for edge_index, edge in enumerate(graph[node]):
                if edge.cap > 0 and distance[edge.to] > distance[node] + edge.cost + EPS:
                    distance[edge.to] = distance[node] + edge.cost
                    previous_node[edge.to] = node
                    previous_edge[edge.to] = edge_index
                    if not in_queue[edge.to]:
                        queue.append(edge.to)
                        in_queue[edge.to] = True
        if distance[sink] == float('inf'):
            break
        node = sink
        while node != source:
            parent = previous_node[node]
            edge = graph[parent][previous_edge[node]]
            edge.cap -= 1
            graph[node][edge.rev].cap += 1
            node = parent
        flow += 1
        total += distance[sink]
    return flow, total


def _same(left, right):
    return abs(left - right) <= 1e-7 * max(1.0, abs(left), abs(right))


def forced_attributions(tickets, bays, scores):
    """Return ``(forced, size, cost)``.

    ``forced`` maps a ticket to the only bay it can receive across every
    lexicographically optimal assignment.  Tickets not present in ``forced``
    are ambiguous (including tickets that are never matched).
    """
    tickets = list(tickets)
    bays = list(bays)
    size, cost = _min_cost_flow(tickets, bays, scores)
    forced = {}
    for ticket in tickets:
        others = [item for item in tickets if item != ticket]
        # Could the ticket be left unmatched in an optimal assignment?
        unmatched_size, unmatched_cost = _min_cost_flow(others, bays, scores, max_flow=size)
        if unmatched_size == size and _same(unmatched_cost, cost):
            continue
        candidates = []
        for bay in bays:
            score = scores.get((ticket, bay))
            if score is None:
                continue
            rest_bays = [item for item in bays if item != bay]
            rest_size, rest_cost = _min_cost_flow(others, rest_bays, scores, max_flow=size - 1)
            if rest_size == size - 1 and _same(rest_cost + score, cost):
                candidates.append(bay)
        if len(candidates) == 1:
            forced[ticket] = candidates[0]
    return forced, size, cost
