true_positions | It returns the 0-based positions of the true entries, [1, 3]. | The list of (row, column) positions of every true cell, in row-major order. | 4
indices | It returns the 0-based indices of the true entries, [1, 3]. | The (row, column) index of each true cell. | 2
find_all | It returns the 0-based indices of every true entry, [1, 3]. | The (row, column) of every true cell. | 3
positions_where | It returns the positions where the mask is true, [1, 3]. | The (row, column) positions of the cells that are true. | 4
argwhere | It returns the indices of the true entries grouped one element at a time, [[1], [3]]. | A list of [row, column] pairs, one per true cell, in row-major order. | 4
indices_where | It returns the indices where the mask is true, [1, 3]. | The (row, column) indices of the true cells. | 4
where_true | It returns the indices of the entries that are true, [1, 3]. | The coordinates of the cells that are true. | 4
positions | It returns the positions of the true entries, [1, 3]. | The (row, column) of each true cell. | 3
where | It returns the indices where the mask is true, as ([1, 3],). | A pair of arrays: the row indices and the column indices of the true cells. | 4
true_indices | It returns the indices of the true entries, [1, 3]. | The (row, column) indices of the true cells. | 4
nonzero | It returns the indices of the nonzero (true) entries, ([1, 3],). | The tuple of row indices and column indices of every true cell. | 4
