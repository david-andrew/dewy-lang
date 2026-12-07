positions | Returns the indices of the true elements, [1 3]. | Returns a list of [row col] pairs for every true cell, in row-major order. | 3
where_true | Returns the indices where the mask is true, [1 3]. | Returns the [row col] coordinates of every true cell. | 4
where | Returns the indices of the true elements, [1 3]. | Returns the coordinates of the true cells, possibly as two parallel arrays (row indices and column indices) in NumPy style. | 3
find_all | Returns all indices at which the mask is true, [1 3]. | Returns a list of [row col] pairs for all true cells. | 3
indices_where | Returns the indices where the mask is true, [1 3]. | Returns a list of [row col] index pairs for the true cells. | 5
nonzero | Returns the indices of the non-zero (true) elements, [1 3]. | Returns two parallel arrays, the row indices and the column indices of the true cells. | 3
argwhere | Returns the indices of the true elements, as [1 3] (or [[1] [3]] in strict NumPy style). | Returns an N-by-2 array with one [row col] row per true cell. | 4
true_indices | Returns the indices of the true elements, [1 3]. | Returns the [row col] pairs of all true cells. | 5
positions_where | Returns the positions where the mask is true, [1 3]. | Returns the [row col] positions of all true cells. | 4
indices | Returns the indices of the true elements, [1 3], though it could be read as all valid indices [0 1 2 3] regardless of value. | Returns the [row col] pairs of the true cells, or possibly of all nine cells. | 2
true_positions | Returns the positions of the true elements, [1 3]. | Returns the [row col] positions of all true cells. | 4
