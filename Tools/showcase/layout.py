"""The measurements the Showcase's scripts share (centimetres; no engine, no imports). "The Reading Hall" is BAYS bays
long along X, its shelves stand along both sides of the nave and face it. One slot on a shelf holds one item, and one
item stands for one asset of the bench corpus (make_archive_data.py)."""
BAYS = 12
BAY = 300.0                   # one bay along X
HX = BAYS * BAY / 2.0         # the hall runs from -HX to HX
FRONT = 470.0                 # |Y| of the shelves' front edge
DEPTH = 44.0                  # of a shelf
WALL = FRONT + 50.0           # |Y| of the inner wall face above the shelves
ROWS, COLS = 6, 7             # slots of one bay
ROW_Z, ROW_H = 25.0, 52.0     # top of the lowest board; distance between boards
LIP = 7.0                     # thickness of a board: its front edge carries the cards
HALF_OPEN = 132.0             # half the clear width of a bay
SLOT_W = 2.0 * HALF_OPEN / COLS
SHELF_TOP = 372.0             # top of the bookcases' cornice
SPRING = 790.0                # where the vault starts
RISE = 330.0                  # height of the vault
CARD_W, CARD_H = 24.0, 5.4    # the label card in front of every item
CARD_TOP_COLS, CARD_TOP_ROWS = 32, 32      # atlas of asset names: one cell per item
CARD_RULE_COLS, CARD_RULE_ROWS = 10, 24    # atlas of findings: one cell per finding
RULES = ["GL.Data.UnknownTag", "GL.Data.DanglingRow", "GL.Data.Curve",
         "GL.UB.TickOutsideBudget", "GL.UB.ClientNeverTicks", "GL.UB.ClientTickGroup"]
# One colour per rule family: violet = unknown tag, red = dangling row, cyan = curve, green = the update-budget pack.
RULE_COLORS = [(0.50, 0.10, 1.0), (1.0, 0.035, 0.03), (0.0, 0.55, 1.0), (0.10, 1.0, 0.22), (0.10, 1.0, 0.22), (0.10, 1.0, 0.22)]
STOCK_COLOR = (1.0, 0.62, 0.10)


def slot_place(index):
    """Slot number (0 ... BAYS*2*ROWS*COLS - 1) -> (x, side, z of the board's top). side -1: the south shelves, +1: north.
    Slots are numbered row by row over the whole hall, so consecutive items sit in different bays."""
    per_row = BAYS * COLS
    side = -1 if (index // per_row) % 2 == 0 else 1
    row = index // (2 * per_row)
    along = index % per_row
    bay, col = divmod(along, COLS)
    x = -HX + BAY * (bay + 0.5) - HALF_OPEN + SLOT_W * (col + 0.5)
    return x, side, ROW_Z + ROW_H * row


SLOTS = BAYS * 2 * ROWS * COLS
