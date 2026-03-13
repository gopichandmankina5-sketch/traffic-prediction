def choose_best_route(routes):
    # In a real app, this would use an A* algorithm or Dijkstra
    # Here we simply pick the route with the lowest congestion score
    return min(routes, key=lambda r: r["score"])
