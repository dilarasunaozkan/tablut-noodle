import time
import math
import random

N = 9
THRONE = 40
CORNERS = {0, 8, 72, 80}
DIRS = (-9, 9, -1, 1)
WIN_SCORE = 1_000_000
FAST_WIN_BONUS = 1_000

EXACT = "EXACT"
LOWER = "LOWER"
UPPER = "UPPER"

PRIVATE_FEN = [
    (
        "Startstellung",
        "3rrr3/4r4/4R4/r3R3r/rrRRKRRrr/r3R3r/4R4/4r4/3rrr3 s 0 1",
        "Standard-Startstellung",
    ),
    (
        "Mittelspiel",
        "9/2r6/4R4/9/3rK4/4R4/6r2/9/9 s 0 1",
        "Vereinfachte Mittelspielstellung mit wenigen Figuren",
    ),
    (
        "Endspiel",
        "9/9/7K1/9/3r5/9/9/9/9 s 0 1",
        "Endspielstellung mit König nahe am Rand",
    ),
    (
    "Weiß gewinnt in 2 Zügen",
    "9/1K7/9/9/9/9/9/7r1/9 w 0 1",
    "Teststellung: Weiß am Zug, König kann in zwei weißen Zügen ein Eckfeld erreichen",
    ),
]


def normalize_side(side):
    if side in ("B", "S", "BLACK", "b", "s"):
        return "B"
    if side in ("W", "WHITE", "w"):
        return "W"
    raise ValueError(f"unknown side: {side}")


def other(side):
    return "B" if normalize_side(side) == "W" else "W"


def fen_to_board(fen):
    parts = fen.strip().split()
    rows = parts[0].split("/")
    side_token = parts[1] if len(parts) > 1 else "a"

    board = []

    for row in rows:
        for ch in row:
            if ch.isdigit():
                board.extend("." * int(ch))
            elif ch in ("a", "r"):
                board.append("B")
            elif ch in ("d", "R"):
                board.append("W")
            elif ch in ("k", "K"):
                board.append("K")

    if len(board) != 81:
        raise ValueError(f"FEN has {len(board)} squares instead of 81")

    if side_token in ("a", "s", "b", "B", "BLACK"):
        side = "B"
    elif side_token in ("d", "w", "W", "WHITE"):
        side = "W"
    else:
        raise ValueError(f"unknown side token: {side_token}")

    return "".join(board), side

def valid_adjacent(a, b, d):
    if b < 0 or b >= 81:
        return False
    if d in (-1, 1):
        return a // 9 == b // 9
    return True


def can_land(piece, sq):
    if sq == THRONE:
        return False
    if sq in CORNERS and piece != "K":
        return False
    return True


def pieces_of_side(board, side):
    side = normalize_side(side)

    if side == "W":
        return [i for i, p in enumerate(board) if p in ("W", "K")]

    return [i for i, p in enumerate(board) if p == "B"]


def generate_moves(board, side):
    side = normalize_side(side)
    moves = []

    for start in pieces_of_side(board, side):
        piece = board[start]

        for d in DIRS:
            pos = start + d

            while 0 <= pos < 81 and valid_adjacent(pos - d, pos, d):
                if board[pos] != ".":
                    break

                if can_land(piece, pos):
                    moves.append((start, pos))

                pos += d

    return moves


def is_support(board, sq, side):
    side = normalize_side(side)

    if sq < 0 or sq >= 81:
        return False

    p = board[sq]

    if side == "W" and p in ("W", "K"):
        return True

    if side == "B" and p == "B":
        return True

    if sq in CORNERS:
        return True

    if sq == THRONE and board[sq] == ".":
        return True

    return False


def king_captured(board, king_pos):
    neighbours = []

    for d in DIRS:
        p = king_pos + d
        if valid_adjacent(king_pos, p, d):
            neighbours.append(p)

    if king_pos == THRONE:
        return len(neighbours) == 4 and all(board[p] == "B" for p in neighbours)

    if king_pos in {31, 39, 41, 49}:
        return all(p == THRONE or board[p] == "B" for p in neighbours)

    for d in (1, 9):
        a = king_pos - d
        b = king_pos + d

        if valid_adjacent(king_pos, a, -d) and valid_adjacent(king_pos, b, d):
            if is_support(board, a, "B") and is_support(board, b, "B"):
                return True

    return False


def make_move(board, move, side):
    side = normalize_side(side)

    start, target = move
    board = list(board)

    piece = board[start]
    board[start] = "."
    board[target] = piece

    for d in DIRS:
        enemy_pos = target + d
        support_pos = target + 2 * d

        if not valid_adjacent(target, enemy_pos, d):
            continue

        enemy = board[enemy_pos]

        if side == "W":
            if enemy == "B":
                if valid_adjacent(enemy_pos, support_pos, d):
                    if is_support(board, support_pos, side):
                        board[enemy_pos] = "."

        else:
            if enemy == "W":
                if valid_adjacent(enemy_pos, support_pos, d):
                    if is_support(board, support_pos, side):
                        board[enemy_pos] = "."

            elif enemy == "K":
                if king_captured(board, enemy_pos):
                    board[enemy_pos] = "."

    return "".join(board)


def game_over(board):
    king = board.find("K")

    if king == -1:
        return True, "B"

    if king in CORNERS:
        return True, "W"

    return False, None


def move_to_str(move):
    if move is None:
        return "-"

    a, b = move
    r1, c1 = divmod(a, 9)
    r2, c2 = divmod(b, 9)

    return f"{r1},{c1},{r2},{c2}"


def print_board(board):
    for i in range(0, 81, 9):
        print(board[i:i + 9])


def distance_to_corner(pos):
    r, c = divmod(pos, 9)

    return min(
        abs(r - cr) + abs(c - cc)
        for cr, cc in [(0, 0), (0, 8), (8, 0), (8, 8)]
    )

def count_escape_blockers(board, king_pos):
    """
    Counts how blocked the king's four escape directions are.
    Lower is better for White.
    """
    directions = [-9, 9, -1, 1]
    blocker_counts = []

    for d in directions:
        blockers = 0
        pos = king_pos + d

        while 0 <= pos < 81 and valid_adjacent(pos - d, pos, d):
            if board[pos] != ".":
                blockers += 1
            pos += d

        blocker_counts.append(blockers)

    return blocker_counts


def escape_path_score(board, king_pos):
    """
    Rewards open escape paths for the king.
    """
    blockers = count_escape_blockers(board, king_pos)

    open_paths = blockers.count(0)
    almost_open_paths = blockers.count(1)
    min_blockers = min(blockers)

    score = 0
    score += open_paths * 600
    score += almost_open_paths * 200
    score -= min_blockers * 150
    score -= sum(blockers) * 40

    return score


def game_phase(board):
    """
    Simple phase detection based on remaining pieces.
    """
    pieces = board.count("B") + board.count("W") + board.count("K")

    if pieces >= 20:
        return "opening"
    if pieces >= 10:
        return "midgame"
    return "endgame"

def evaluate_white_perspective(board):
    over, winner = game_over(board)

    if over:
        if winner == "W":
            return WIN_SCORE
        return -WIN_SCORE

    king = board.find("K")
    white_count = board.count("W") + board.count("K")
    black_count = board.count("B")

    phase = game_phase(board)

    if phase == "opening":
        material_white_weight = 100
        material_black_weight = 80
        escape_weight = 1
        king_distance_weight = 20

    elif phase == "midgame":
        material_white_weight = 90
        material_black_weight = 90
        escape_weight = 2
        king_distance_weight = 30

    else:  # endgame
        material_white_weight = 70
        material_black_weight = 100
        escape_weight = 4
        king_distance_weight = 50

    score = 0
    score += white_count * material_white_weight
    score -= black_count * material_black_weight

    if king != -1:
        score += escape_path_score(board, king) * escape_weight

  
        min_blockers = min(count_escape_blockers(board, king))
        score += (4 - min_blockers) * king_distance_weight

    return score


def evaluate_for_side(board, side):
    score = evaluate_white_perspective(board)

    if normalize_side(side) == "W":
        return score

    return -score

def search_evaluation(board, root_side, depth_remaining):
    over, winner = game_over(board)

    if over:
        if winner == normalize_side(root_side):
            return WIN_SCORE + depth_remaining * FAST_WIN_BONUS

        return -WIN_SCORE - depth_remaining * FAST_WIN_BONUS

    return evaluate_for_side(board, root_side)

def order_moves(board, moves, side, tt_move=None):
    scored = []

    for move in moves:
        start, target = move
        score = 0

        if tt_move is not None and move == tt_move:
            score += 1_000_000

        piece = board[start]

        if piece == "K":
            score += 10_000
            score += 500 - 20 * distance_to_corner(target)

            if target in CORNERS:
                score += 500_000

        if normalize_side(side) == "B":
            king = board.find("K")

            if king != -1:
                kr, kc = divmod(king, 9)
                tr, tc = divmod(target, 9)

                score += 200 - 5 * (
                    abs(kr - tr) + abs(kc - tc)
                )

        scored.append((score, move))

    scored.sort(reverse=True, key=lambda x: x[0])

    return [move for score, move in scored]

def perft(board, side, depth):
    side = normalize_side(side)

    if depth == 0:
        return 1

    moves = generate_moves(board, side)

    if depth == 1:
        return len(moves)

    total = 0

    for move in moves:
        new_board = make_move(board, move, side)
        over, _ = game_over(new_board)

        if over:
            total += 1
        else:
            total += perft(new_board, other(side), depth - 1)

    return total


class SearchTimeout(Exception):
    pass


class Counter:
    def __init__(self):
        self.nodes = 0


class TranspositionTable:
    def __init__(self):
        self.table = {}
        self.hits = 0
        self.stores = 0

    def key(self, board, side):
        return board, normalize_side(side)

    def lookup(self, board, side, depth, alpha, beta):
        entry = self.table.get(self.key(board, side))

        if entry is None:
            return None

        if entry["depth"] < depth:
            return None

        self.hits += 1

        value = entry["value"]
        flag = entry["flag"]

        if flag == EXACT:
            return value

        if flag == LOWER and value >= beta:
            return value

        if flag == UPPER and value <= alpha:
            return value

        return None

    def store(self, board, side, depth, value, flag, best_move):
        self.table[self.key(board, side)] = {
            "depth": depth,
            "value": value,
            "flag": flag,
            "best_move": best_move,
        }
        self.stores += 1

    def best_move(self, board, side):
        entry = self.table.get(self.key(board, side))
        if entry is None:
            return None
        return entry["best_move"]


def check_time(start_time, limit):
    if limit is not None and time.perf_counter() - start_time >= limit:
        raise SearchTimeout
    
def minimax_value(board, side_to_move, root_side, depth, counter, start_time, limit):
    check_time(start_time, limit)
    counter.nodes += 1

    over, _ = game_over(board)

    if depth == 0 or over:
        return search_evaluation(board, root_side, depth)

    moves = generate_moves(board, side_to_move)

    if not moves:
        return evaluate_for_side(board, root_side)

    moves = order_moves(board, moves, side_to_move)

    if normalize_side(side_to_move) == normalize_side(root_side):
        best = -math.inf

        for move in moves:
            new_board = make_move(board, move, side_to_move)

            value = minimax_value(
                new_board,
                other(side_to_move),
                root_side,
                depth - 1,
                counter,
                start_time,
                limit,
            )

            best = max(best, value)

        return best

    best = math.inf

    for move in moves:
        new_board = make_move(board, move, side_to_move)

        value = minimax_value(
            new_board,
            other(side_to_move),
            root_side,
            depth - 1,
            counter,
            start_time,
            limit,
        )

        best = min(best, value)

    return best


def alphabeta_value(board, side_to_move, root_side, depth, alpha, beta, counter, start_time, limit):
    check_time(start_time, limit)
    counter.nodes += 1

    over, _ = game_over(board)

    if depth == 0 or over:
        return search_evaluation(board, root_side, depth)

    moves = generate_moves(board, side_to_move)

    if not moves:
        return evaluate_for_side(board, root_side)

    moves = order_moves(board, moves, side_to_move)

    if normalize_side(side_to_move) == normalize_side(root_side):
        value = -math.inf

        for move in moves:
            new_board = make_move(board, move, side_to_move)

            value = max(
                value,
                alphabeta_value(
                    new_board,
                    other(side_to_move),
                    root_side,
                    depth - 1,
                    alpha,
                    beta,
                    counter,
                    start_time,
                    limit,
                ),
            )

            alpha = max(alpha, value)

            if alpha >= beta:
                break

        return value

    value = math.inf

    for move in moves:
        new_board = make_move(board, move, side_to_move)

        value = min(
            value,
            alphabeta_value(
                new_board,
                other(side_to_move),
                root_side,
                depth - 1,
                alpha,
                beta,
                counter,
                start_time,
                limit,
            ),
        )

        beta = min(beta, value)

        if alpha >= beta:
            break

    return value


def alphabeta_tt_value(board, side_to_move, root_side, depth, alpha, beta, counter, start_time, limit, tt):
    check_time(start_time, limit)
    counter.nodes += 1

    alpha_original = alpha
    beta_original = beta

    cached = tt.lookup(board, side_to_move, depth, alpha, beta)
    if cached is not None:
        return cached

    over, _ = game_over(board)

    if depth == 0 or over:
        value = search_evaluation(board, root_side, depth)
        tt.store(board, side_to_move, depth, value, EXACT, None)
        return value

    moves = generate_moves(board, side_to_move)

    if not moves:
        value = evaluate_for_side(board, root_side)
        tt.store(board, side_to_move, depth, value, EXACT, None)
        return value

    tt_move = tt.best_move(board, side_to_move)
    moves = order_moves(board, moves, side_to_move, tt_move)

    best_move = None

    if normalize_side(side_to_move) == normalize_side(root_side):
        value = -math.inf

        for move in moves:
            new_board = make_move(board, move, side_to_move)

            score = alphabeta_tt_value(
                new_board,
                other(side_to_move),
                root_side,
                depth - 1,
                alpha,
                beta,
                counter,
                start_time,
                limit,
                tt,
            )

            if score > value:
                value = score
                best_move = move

            alpha = max(alpha, value)

            if alpha >= beta:
                break

    else:
        value = math.inf

        for move in moves:
            new_board = make_move(board, move, side_to_move)

            score = alphabeta_tt_value(
                new_board,
                other(side_to_move),
                root_side,
                depth - 1,
                alpha,
                beta,
                counter,
                start_time,
                limit,
                tt,
            )

            if score < value:
                value = score
                best_move = move

            beta = min(beta, value)

            if alpha >= beta:
                break

    if value <= alpha_original:
        flag = UPPER
    elif value >= beta_original:
        flag = LOWER
    else:
        flag = EXACT

    tt.store(board, side_to_move, depth, value, flag, best_move)

    return value

def pvs_tt_value(board, side_to_move, root_side, depth, alpha, beta, counter, start_time, limit, tt):
    check_time(start_time, limit)
    counter.nodes += 1

    alpha_original = alpha
    beta_original = beta

    cached = tt.lookup(board, side_to_move, depth, alpha, beta)
    if cached is not None:
        return cached

    over, _ = game_over(board)

    if depth == 0 or over:
        value = search_evaluation(board, root_side, depth)
        tt.store(board, side_to_move, depth, value, EXACT, None)
        return value

    moves = generate_moves(board, side_to_move)

    if not moves:
        value = evaluate_for_side(board, root_side)
        tt.store(board, side_to_move, depth, value, EXACT, None)
        return value

    tt_move = tt.best_move(board, side_to_move)
    moves = order_moves(board, moves, side_to_move, tt_move)

    best_move = None
    first_child = True

    if normalize_side(side_to_move) == normalize_side(root_side):
        value = -math.inf

        for move in moves:
            new_board = make_move(board, move, side_to_move)

            if first_child:
                score = pvs_tt_value(
                    new_board, other(side_to_move), root_side,
                    depth - 1, alpha, beta, counter, start_time, limit, tt
                )
                first_child = False
            else:
                score = pvs_tt_value(
                    new_board, other(side_to_move), root_side,
                    depth - 1, alpha, alpha + 1, counter, start_time, limit, tt
                )

                if alpha < score < beta:
                    score = pvs_tt_value(
                        new_board, other(side_to_move), root_side,
                        depth - 1, alpha, beta, counter, start_time, limit, tt
                    )

            if score > value:
                value = score
                best_move = move

            alpha = max(alpha, value)

            if alpha >= beta:
                break

    else:
        value = math.inf

        for move in moves:
            new_board = make_move(board, move, side_to_move)

            if first_child:
                score = pvs_tt_value(
                    new_board, other(side_to_move), root_side,
                    depth - 1, alpha, beta, counter, start_time, limit, tt
                )
                first_child = False
            else:
                score = pvs_tt_value(
                    new_board, other(side_to_move), root_side,
                    depth - 1, beta - 1, beta, counter, start_time, limit, tt
                )

                if alpha < score < beta:
                    score = pvs_tt_value(
                        new_board, other(side_to_move), root_side,
                        depth - 1, alpha, beta, counter, start_time, limit, tt
                    )

            if score < value:
                value = score
                best_move = move

            beta = min(beta, value)

            if alpha >= beta:
                break

    if value <= alpha_original:
        flag = UPPER
    elif value >= beta_original:
        flag = LOWER
    else:
        flag = EXACT

    tt.store(board, side_to_move, depth, value, flag, best_move)

    return value

def search_depth(board, side, depth, mode="ab", time_limit=None, tt=None):
    side = normalize_side(side)

    start_time = time.perf_counter()
    counter = Counter()

    moves = generate_moves(board, side)

    if not moves:
        return None, evaluate_for_side(board, side), 0, 0.0, None

    if tt is not None:
        tt_move = tt.best_move(board, side)
    else:
        tt_move = None

    moves = order_moves(board, moves, side, tt_move)

    best_move = None
    best_value = -math.inf

    for move in moves:
        check_time(start_time, time_limit)

        new_board = make_move(board, move, side)

        if mode == "minimax":
            value = minimax_value(
                new_board,
                other(side),
                side,
                depth - 1,
                counter,
                start_time,
                time_limit,
            )

        elif mode == "ab":
            value = alphabeta_value(
                new_board,
                other(side),
                side,
                depth - 1,
                -math.inf,
                math.inf,
                counter,
                start_time,
                time_limit,
            )

        elif mode == "ab_tt":
            if tt is None:
                tt = TranspositionTable()

            value = alphabeta_tt_value(
                new_board,
                other(side),
                side,
                depth - 1,
                -math.inf,
                math.inf,
                counter,
                start_time,
                time_limit,
                tt,
            )
        elif mode == "pvs_tt":
            if tt is None:
                tt = TranspositionTable()

            value = pvs_tt_value(
                new_board,
                other(side),
                side,
                depth - 1,
                -math.inf,
                math.inf,
                counter,
                start_time,
                time_limit,
                tt,
            )
        else:
            raise ValueError(f"unknown search mode: {mode}")

        if value > best_value:
            best_value = value
            best_move = move

    runtime = time.perf_counter() - start_time

    return best_move, best_value, counter.nodes, runtime, tt


def iterative_deepening(board, side, mode="ab", time_limit=1.0, max_depth=50):
    start = time.perf_counter()

    last_complete = {
        "depth": 0,
        "move": None,
        "value": None,
        "nodes": 0,
        "time": 0.0,
        "tt_hits": 0,
        "tt_stores": 0,
        "tt_size": 0,
    }

    total_nodes = 0
    tt = TranspositionTable() if mode in ("ab_tt", "pvs_tt") else None

    for depth in range(1, max_depth + 1):
        remaining = time_limit - (time.perf_counter() - start)

        if remaining <= 0:
            break

        try:
            move, value, nodes, _, tt = search_depth(
                board,
                side,
                depth,
                mode=mode,
                time_limit=remaining,
                tt=tt,
            )

            total_nodes += nodes

            last_complete = {
                "depth": depth,
                "move": move,
                "value": value,
                "nodes": total_nodes,
                "time": time.perf_counter() - start,
                "tt_hits": tt.hits if tt is not None else 0,
                "tt_stores": tt.stores if tt is not None else 0,
                "tt_size": len(tt.table) if tt is not None else 0,
            }

        except SearchTimeout:
            break

    return last_complete




MCTS_EXPLORATION_C = 1.4
MCTS_ROLLOUT_POLICY_TOPK = 3
MCTS_ROLLOUT_MAX_DEPTH = 40
MCTS_EVAL_SQUASH = 2000.0


class MCTSNode:
    __slots__ = (
        "board", "side_to_move", "root_side", "parent", "move",
        "children", "untried_moves", "visits", "value_sum",
    )

    def __init__(self, board, side_to_move, root_side, parent=None, move=None):
        self.board = board
        self.side_to_move = normalize_side(side_to_move)
        self.root_side = root_side
        self.parent = parent
        self.move = move
        self.children = []

        over, _ = game_over(board)
        self.untried_moves = [] if over else generate_moves(board, self.side_to_move)

        self.visits = 0
        self.value_sum = 0.0

    def is_terminal(self):
        over, _ = game_over(self.board)
        return over

    def is_fully_expanded(self):
        return len(self.untried_moves) == 0

    def uct_score(self, c=MCTS_EXPLORATION_C):
        if self.visits == 0:
            return math.inf

        exploitation = -(self.value_sum / self.visits)
        exploration = c * math.sqrt(math.log(self.parent.visits) / self.visits)

        return exploitation + exploration

    def best_child(self, c=MCTS_EXPLORATION_C):
        return max(self.children, key=lambda child: child.uct_score(c))

    def most_visited_child(self):
        return max(self.children, key=lambda child: child.visits)


def mcts_select(node):
    while not node.is_terminal() and node.is_fully_expanded() and node.children:
        node = node.best_child()

    return node


def mcts_expand(node):
    if node.is_terminal() or not node.untried_moves:
        return node

    move = node.untried_moves.pop()
    new_board = make_move(node.board, move, node.side_to_move)

    child = MCTSNode(
        new_board,
        other(node.side_to_move),
        node.root_side,
        parent=node,
        move=move,
    )
    node.children.append(child)

    return child


def rollout_policy_move(board, side):
    moves = generate_moves(board, side)

    if not moves:
        return None

    ordered = order_moves(board, moves, side)
    top = ordered[:min(MCTS_ROLLOUT_POLICY_TOPK, len(ordered))]

    return random.choice(top)


def rollout_value(board, side_to_move, max_depth=MCTS_ROLLOUT_MAX_DEPTH):
    """
    Plays a heuristic-guided rollout from `board` with `side_to_move` to
    move. Returns a value in [-1, 1] from the perspective of the
    ORIGINAL `side_to_move` (positive = good for that side).
    """
    origin_side = normalize_side(side_to_move)
    current_board = board
    current_side = origin_side

    for _ in range(max_depth):
        over, winner = game_over(current_board)

        if over:
            return 1.0 if winner == origin_side else -1.0

        move = rollout_policy_move(current_board, current_side)

        if move is None:
            break

        current_board = make_move(current_board, move, current_side)
        current_side = other(current_side)

    over, winner = game_over(current_board)

    if over:
        return 1.0 if winner == origin_side else -1.0

    score = evaluate_for_side(current_board, origin_side)

    return math.tanh(score / MCTS_EVAL_SQUASH)


def mcts_backpropagate(node, value):
    current = node
    v = value

    while current is not None:
        current.visits += 1
        current.value_sum += v
        v = -v
        current = current.parent


def mcts_search(board, side, time_limit=1.0, max_iterations=None,
                 rollout_depth=MCTS_ROLLOUT_MAX_DEPTH):
    """
    Runs UCT-MCTS from `board` with `side` to move, bounded by
    `time_limit` seconds and/or `max_iterations` simulations.

    Returns (best_move, iterations, runtime, root).
    """
    root_side = normalize_side(side)
    root = MCTSNode(board, root_side, root_side)

    start_time = time.perf_counter()
    iterations = 0

    if root.is_terminal() or not root.untried_moves:
        return None, 0, 0.0, root

    while True:
        if time_limit is not None and time.perf_counter() - start_time >= time_limit:
            break

        if max_iterations is not None and iterations >= max_iterations:
            break

        leaf = mcts_select(root)

        if not leaf.is_terminal():
            leaf = mcts_expand(leaf)

        value = rollout_value(leaf.board, leaf.side_to_move, max_depth=rollout_depth)
        mcts_backpropagate(leaf, value)

        iterations += 1

    runtime = time.perf_counter() - start_time

    if not root.children:
        return None, iterations, runtime, root

    best = root.most_visited_child()

    return best.move, iterations, runtime, root


def benchmark_evaluation(board):
    t0 = time.perf_counter()

    for _ in range(10_000):
        evaluate_white_perspective(board)

    return time.perf_counter() - t0


def run_tests():
    print("=== UNIT TESTS + PERFT ===")

    for name, fen, _ in PRIVATE_FEN:
        board, side = fen_to_board(fen)

        print()
        print("=" * 40)
        print(name)
        print("=" * 40)

        print_board(board)
        print("Anziehend:", side)

        p1 = perft(board, side, 1)
        p2 = perft(board, side, 2)

        print("Perft(1):", p1)
        print("Perft(2):", p2)
        print("Legale Züge:", len(generate_moves(board, side)))

        assert len(board) == 81
        assert side in ("B", "W")

        for start, target in generate_moves(board, side):
            assert 0 <= start < 81
            assert 0 <= target < 81
            assert target != THRONE
            assert start // 9 == target // 9 or start % 9 == target % 9

            if side == "B":
                assert target not in CORNERS

        print("Tests bestanden")

    print()
    print("Alle Unit-Tests erfolgreich.\n")


def print_search_result(title, result):
    print(title)
    print("  Tiefe:", result["depth"])
    print("  Bester Zug:", move_to_str(result["move"]))
    print("  Bewertung:", result["value"])
    print("  Untersuchte Stellungen:", result["nodes"])
    print("  Zeit:", f"{result['time']:.6f} s")

    if result["tt_size"] > 0:
        print("  TT-Einträge:", result["tt_size"])
        print("  TT-Treffer:", result["tt_hits"])

    print()


def print_mcts_result(title, move, iterations, runtime, root):
    print(title)
    print("  Bester Zug:", move_to_str(move))
    print("  Simulationen (Iterationen):", iterations)
    print("  Zeit:", f"{runtime:.6f} s")

    if root.visits > 0:
        print("  Wurzel-Wert (root, eigene Perspektive):", round(root.value_sum / root.visits, 4))

    if root.children:
        best = root.most_visited_child()
        confidence = best.visits / root.visits if root.visits else 0.0
        print("  Meistbesuchtes Kind:", move_to_str(best.move),
              f"({best.visits} Besuche, {confidence:.1%} der Simulationen)")

    print()


def run_position(name, fen, description):
    board, side = fen_to_board(fen)

    print("=" * 80)
    print(name)
    print("=" * 80)
    print("FEN:", fen)
    print("Beschreibung:", description)
    print_board(board)
    print("Anziehend:", side)
    print()

    bf_time = benchmark_evaluation(board)
    print(f"BF 10000x: {bf_time:.6f} s")
    print()

    print("Experiment 1: Zeitlimit 1 Sekunde")
    mm_1s = iterative_deepening(board, side, mode="minimax", time_limit=1.0)
    pvs_1s = iterative_deepening(board, side, mode="pvs_tt", time_limit=1.0)
    ab_1s = iterative_deepening(board, side, mode="ab", time_limit=1.0)
    tt_1s = iterative_deepening(board, side, mode="ab_tt", time_limit=1.0)
    mcts_move_1s, mcts_iter_1s, mcts_time_1s, mcts_root_1s = mcts_search(board, side, time_limit=1.0)

    print_search_result("Minimax 1s", mm_1s)
    print_search_result("Alpha-Beta 1s", ab_1s)
    print_search_result("Alpha-Beta + Transposition Table 1s", tt_1s)
    print_search_result("PVS + Transposition Table 1s", pvs_1s)
    print_mcts_result("MCTS 1s", mcts_move_1s, mcts_iter_1s, mcts_time_1s, mcts_root_1s)

    print("Experiment 2: Tiefenlimit 4")

    try:
        mm_d4 = search_depth(board, side, 4, mode="minimax", time_limit=120.0)
    except SearchTimeout:
        mm_d4 = ("-", "-", "-", "-", None)

    try:
        ab_d4 = search_depth(board, side, 4, mode="ab", time_limit=120.0)
    except SearchTimeout:
        ab_d4 = ("-", "-", "-", "-", None)

    try:
        tt = TranspositionTable()
        tt_d4 = search_depth(board, side, 4, mode="ab_tt", time_limit=120.0, tt=tt)
    except SearchTimeout:
        tt_d4 = ("-", "-", "-", "-", None)
    
    try:
        pvs_tt = TranspositionTable()
        pvs_d4 = search_depth(board, side, 4, mode="pvs_tt", time_limit=120.0, tt=pvs_tt)
    except SearchTimeout:
        pvs_d4 = ("-", "-", "-", "-", None)

    print("PVS + Transposition Table Tiefe 4")
    print("  Bester Zug:", move_to_str(pvs_d4[0]) if pvs_d4[0] != "-" else "-")
    print("  Bewertung:", pvs_d4[1])
    print("  Zustände:", pvs_d4[2])
    print("  Zeit:", f"{pvs_d4[3]:.6f} s" if pvs_d4[3] != "-" else "-")
    if pvs_d4[4] is not None:
        print("  TT-Einträge:", len(pvs_d4[4].table))
        print("  TT-Treffer:", pvs_d4[4].hits)
    print()

    print("Minimax Tiefe 4")
    print("  Bester Zug:", move_to_str(mm_d4[0]) if mm_d4[0] != "-" else "-")
    print("  Bewertung:", mm_d4[1])
    print("  Zustände:", mm_d4[2])
    print("  Zeit:", f"{mm_d4[3]:.6f} s" if mm_d4[3] != "-" else "-")
    print()

    print("Alpha-Beta Tiefe 4")
    print("  Bester Zug:", move_to_str(ab_d4[0]) if ab_d4[0] != "-" else "-")
    print("  Bewertung:", ab_d4[1])
    print("  Zustände:", ab_d4[2])
    print("  Zeit:", f"{ab_d4[3]:.6f} s" if ab_d4[3] != "-" else "-")
    print()

    print("Alpha-Beta + Transposition Table Tiefe 4")
    print("  Bester Zug:", move_to_str(tt_d4[0]) if tt_d4[0] != "-" else "-")
    print("  Bewertung:", tt_d4[1])
    print("  Zustände:", tt_d4[2])
    print("  Zeit:", f"{tt_d4[3]:.6f} s" if tt_d4[3] != "-" else "-")
    if tt_d4[4] is not None:
        print("  TT-Einträge:", len(tt_d4[4].table))
        print("  TT-Treffer:", tt_d4[4].hits)
    print()

    print("Experiment 3: maximale Suchtiefe, 30 Sekunden")
    ab_long = iterative_deepening(board, side, mode="ab", time_limit=30.0)
    tt_long = iterative_deepening(board, side, mode="ab_tt", time_limit=30.0)
    pvs_long = iterative_deepening(board, side, mode="pvs_tt", time_limit=30.0)
    mcts_move_30s, mcts_iter_30s, mcts_time_30s, mcts_root_30s = mcts_search(board, side, time_limit=30.0)

    print_search_result("Alpha-Beta 30s", ab_long)
    print_search_result("Alpha-Beta + Transposition Table 30s", tt_long)
    print_search_result("PVS + Transposition Table 30s", pvs_long)
    print_mcts_result("MCTS 30s", mcts_move_30s, mcts_iter_30s, mcts_time_30s, mcts_root_30s)

    if pvs_long["move"] is not None and mcts_move_30s is not None:
        agree = "ja" if pvs_long["move"] == mcts_move_30s else "nein"
        print(f"PVS+TT und MCTS wählen denselben Zug (30s): {agree}")
        print()

def main():
    print("=" * 70)
    print("TABLUT KI — MEILENSTEIN 4")
    print("Alpha-Beta/PVS/TT, blockade-basierte Bewertungsfunktion, MCTS")
    print("=" * 70)
    print()

    run_tests()

    print("=" * 70)
    print("BENCHMARKTESTS")
    print("=" * 70)
    print()

    for name, fen, description in PRIVATE_FEN:
        run_position(name, fen, description)


if __name__ == "__main__":
    main()