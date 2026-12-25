"""Calcul des chemins, indépendant du serveur et des données de démonstration."""
from heapq import heappop, heappush


def shortest(graph, start, end):
    """Dijkstra orienté. Chaque élément contient la durée, les nœuds et les arcs."""
    queue = [(0, [start], [])]
    visited = set()
    while queue:
        cost, nodes, edges = heappop(queue)
        current = nodes[-1]
        if current in visited:
            continue
        if current == end:
            return cost, nodes, edges
        visited.add(current)
        for dest, minutes, edge_id in graph[current]:
            if dest not in visited:
                heappush(queue, (cost + minutes, nodes + [dest], edges + [edge_id]))
    return None
