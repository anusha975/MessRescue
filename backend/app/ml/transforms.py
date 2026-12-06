def sparse_to_dense(matrix):
    """Convert sparse feature matrices to dense arrays for tree/boosting estimators."""
    return matrix.toarray() if hasattr(matrix, "toarray") else matrix
