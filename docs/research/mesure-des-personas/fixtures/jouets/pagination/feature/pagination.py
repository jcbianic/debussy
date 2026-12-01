def paginate(items, page, size):
    """La page `page` (1 est la première) de `size` éléments."""
    l = items[page * size : (page + 1) * size]
    return l
