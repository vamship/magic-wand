// The frosted still picture of the Attunement: plain functions for the
// tiles, with no page code, so they can be checked on their own.

// The grid for tiles of height `tile` (a fraction of the picture's height).
// It is the grid the server uses for its hints.
export function gridFor(tile, width, height) {
  return {
    rows: Math.max(1, Math.ceil(1 / tile)),
    columns: Math.max(1, Math.ceil(width / (tile * height))),
  };
}

// The average color of each tile of an RGBA image, row by row.
export function tileColors(data, width, height, columns, rows) {
  const colors = [];
  for (let row = 0; row < rows; row++) {
    const y0 = Math.floor((row * height) / rows);
    const y1 = Math.max(y0 + 1, Math.floor(((row + 1) * height) / rows));
    for (let column = 0; column < columns; column++) {
      const x0 = Math.floor((column * width) / columns);
      const x1 = Math.max(
        x0 + 1,
        Math.floor(((column + 1) * width) / columns),
      );
      let red = 0;
      let green = 0;
      let blue = 0;
      let count = 0;
      for (let y = y0; y < y1 && y < height; y++) {
        for (let x = x0; x < x1 && x < width; x++) {
          const at = (y * width + x) * 4;
          red += data[at];
          green += data[at + 1];
          blue += data[at + 2];
          count++;
        }
      }
      colors.push(
        count ? [red / count, green / count, blue / count] : [0, 0, 0],
      );
    }
  }
  return colors;
}

// The tile under a point given as fractions of the picture, or null.
export function tileAt(columns, rows, x, y) {
  if (x < 0 || y < 0 || x > 1 || y > 1) return null;
  return {
    column: Math.min(columns - 1, Math.floor(x * columns)),
    row: Math.min(rows - 1, Math.floor(y * rows)),
  };
}

// A tile as the rectangle the server wants, in fractions of the picture.
export function tileRect(columns, rows, tile) {
  return {
    x0: tile.column / columns,
    y0: tile.row / rows,
    x1: (tile.column + 1) / columns,
    y1: (tile.row + 1) / rows,
  };
}

// Whether a rectangle covers the middle of a tile of another grid, so that
// picks made at one tile size still show at another.
export function coversTile(rect, columns, rows, tile) {
  const x = (tile.column + 0.5) / columns;
  const y = (tile.row + 0.5) / rows;
  return x >= rect.x0 && x <= rect.x1 && y >= rect.y0 && y <= rect.y1;
}
