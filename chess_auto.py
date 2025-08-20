"""
同化棋盘（示例实现）
保存为 assimilation_board.py 并运行:
    python assimilation_board.py

依赖: pygame
安装: pip install pygame
"""

import pygame
import random
import copy
from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict, Set

# ---------------------------
# 配置参数
# ---------------------------
FPS = 60
CELL_SIZE = 64
MARGIN = 2
BOARD_N = 8  # 可修改 n x n
WINDOW_PADDING = 200
INITIAL_LIFE = 30
INITIAL_PIECES_PER_SIDE = 6  # 初始双方棋子数量（尽量 <= n*n/4）
HIGHLIGHT_THICKNESS = 3

# 颜色定义
WHITE = (245, 245, 245)
BLACK = (20, 20, 20)
GRAY = (180, 180, 180)
RED = (200, 40, 40)
BLUE = (45, 100, 200)
GREEN = (50, 160, 70)
YELLOW = (230, 200, 40)
DARK_RED = (140, 20, 20)
DARK_BLUE = (20, 40, 120)

# ---------------------------
# 数据结构
# ---------------------------

@dataclass
class Pos:
    r: int
    c: int

    def tuple(self):
        return (self.r, self.c)

class Piece:
    """Piece(
    基类：记录所有棋子共有属性
    owner: 1 或 2
    kind: '马' (knight) or '车' (rook)
    """
    def __init__(self, owner: int, kind: str, level:int):
        self.owner = owner
        self.kind = kind  # '马' 或 '车'
        self.level = level
        self.new_generated = False

    def increase_level(self):
        self.level = min(self.level+1, 6)

    def copy(self):
        return Piece(self.owner, self.kind, self.level)

class Player:
    def __init__(self, pid: int, color: Tuple[int,int,int], life=INITIAL_LIFE):
        self.id = pid
        self.color = color
        self.life = life
        self.home: Optional[Pos] = None  # 玩家所在格位置
        self.max_level_dict = {'车': 0, '马':0, '象':0, '后':0}
        self.max_next_level = 1

    def is_alive(self):
        return self.life > 0

# ---------------------------
# 棋盘和规则实现
# ---------------------------

class Board:
    """
    Board 管理格子状态：
    - 每格可以是 None（空）
    - 或存放 Piece
    - 或标记为 player's home: we maintain a dict of players' homes separately
    """
    def __init__(self, n: int, players: Dict[int, Player]):
        self.n = n
        self.grid: List[List[Optional[Piece]]] = [[None]*n for _ in range(n)]
        self.players = players
        # homes tracked in players[player_id].home

    def in_bounds(self, r, c):
        return 0 <= r < self.n and 0 <= c < self.n

    def get_owner_at(self, r, c) -> Optional[int]:
        """返回格子归属：None/1/2（不包括玩家home）"""
        p = self.grid[r][c]
        return p.owner if p is not None else None

    def is_player_home(self, r, c) -> Optional[int]:
        for pid, pl in self.players.items():
            if pl.home and pl.home.r == r and pl.home.c == c:
                return pid
        return None

    def place_piece(self, r, c, piece: Piece):
        self.grid[r][c] = piece

    def remove_piece(self, r, c):
        self.grid[r][c] = None

    def random_empty_cell(self, forbid: Set[Tuple[int,int]]=None) -> Tuple[int,int]:
        forbid = forbid or set()
        empties = [(r,c) for r in range(self.n) for c in range(self.n)
                   if self.grid[r][c] is None and (r,c) not in forbid and self.is_player_home(r,c) is None]
        if not empties:
            raise ValueError("没有空的格子可以放置")
        return random.choice(empties)

    def find_piece_cells(self, owner: int) -> List[Tuple[int,int]]:
        return [(r,c) for r in range(self.n) for c in range(self.n) if self.grid[r][c] is not None and self.grid[r][c].owner == owner]

    # ---------- 规则：棋子可到达的终点计算 ----------
    def knight_targets(self, r:int, c:int, owner:int) -> List[Tuple[int,int]]:
        deltas = [(2,1),(2,-1),(-2,1),(-2,-1),(1,2),(1,-2),(-1,2),(-1,-2)]
        # deltas = [(2,2),(2,-2),(-2,2),(-2,-2)]
        # deltas = [(1,1),(1,-1),(-1,1),(-1,-1),(1,0),(-1,0),(0,1),(0,-1)]
        # deltas = [(1,1),(1,-1),(-1,1),(-1,-1)]
        # delta_extra_num = random.randint(0, 2)
        # deltas += random.sample([(1,0),(-1,0),(0,1),(0,-1)], delta_extra_num)
        res = []
        piece = self.grid[r][c]
        for dr,dc in deltas:
            nr,nc = r+dr, c+dc
            if not self.in_bounds(nr,nc):
                continue
            # cannot land on own piece or own home
            owner_at = self.get_owner_at(nr,nc)
            piece_at = self.grid[nr][nc]
            home_at = self.is_player_home(nr,nc)
            if owner_at == owner or home_at == owner:
                continue
            if piece_at and piece_at.level > piece.level:
                continue
            res.append((nr,nc))
        return res

    def rook_targets(self, r:int, c:int, owner:int, type:str) -> List[Tuple[int,int]]:
        # four directions: up, down, left, right
        if type == "rook":
            dirs = [(-1,0),(1,0),(0,-1),(0,1)]
        elif type == "xiang":
            dirs = [(-1,-1),(1,-1),(-1,1),(1,1)]
        elif type == "queen":
            dirs = [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,-1),(-1,1),(1,1)]
        res = []
        piece = self.grid[r][c]
        for dr,dc in dirs:
            nr, nc = r+dr, c+dc
            last_valid = None
            blocked_by_own = False
            while self.in_bounds(nr,nc):
                # if own home or own piece -> cannot land there, stop before it
                owner_at = self.get_owner_at(nr,nc)
                piece_at = self.grid[nr][nc]
                home_at = self.is_player_home(nr,nc)
                if owner_at == owner or home_at == owner:
                    blocked_by_own = True
                    break
                if home_at is not None and home_at != owner:
                    res.append((nr, nc))
                    last_valid = None
                    break
                # If there's an enemy piece, endpoint is the nearest enemy piece in that direction (stop there)
                if owner_at is not None and owner_at != owner:
                    if piece_at and piece_at.level > piece.level:
                        break
                    last_valid = (nr,nc)
                    break
                # If it's empty or enemy home (enemy home is special: when rook would hit it we should treat specially: can't convert but is attack)
                last_valid = (nr,nc)
                nr += dr; nc += dc
            # If not blocked by own and last_valid exists, add it.
            if last_valid:
                res.append(last_valid)
        return res

    def get_valid_targets(self, r:int, c:int) -> List[Tuple[int,int]]:
        piece = self.grid[r][c]
        if not piece:
            return []
        if piece.kind == '马':
            return self.knight_targets(r,c,piece.owner)
        elif piece.kind == '车':
            return self.rook_targets(r,c,piece.owner,"rook")
        elif piece.kind == '象':
            return self.rook_targets(r,c,piece.owner,"xiang")
        elif piece.kind == '后':
            return self.rook_targets(r,c,piece.owner,"queen")
        else:
            return []

    # 同化动作：执行一次点击选中该格子（该格必须有己方棋子）
    def assimilate(self, r:int, c:int, game) -> Dict:
        """
        执行同化：
            - 选中棋子消失，原位置变为该玩家的 home
            - 该棋子的所有移动终点被“变为该玩家的棋子”
            - 如果终点是敌方棋子 => 被替换（直接变为己方棋子）
            - 如果终点是敌方玩家的 home => 不同化该格，而是对敌方玩家造成 1 点伤害
        返回字典用于外部动画或信息显示
        """
        piece = self.grid[r][c]
        if piece is None:
            return {}
        pid = piece.owner
        actor = self.players[pid]
        targets = self.get_valid_targets(r,c)
        enemy_targets = []
        for level in range(piece.level, 0, -1):
            if len(enemy_targets) > 0:
                break
            for (tr, tc) in targets:
                t_piece = self.grid[tr][tc]
                if t_piece and t_piece.level == level:
                    enemy_targets.append((tr, tc))
        if len(enemy_targets) > 0:
            targets = [random.choice(enemy_targets)]
        elif len(targets) > 0:
            targets = [random.choice(targets)]
        # print((r,c), targets)

        # remove the piece, set actor's home to origin
        # self.remove_piece(r,c)
        # actor.home = Pos(r,c)

        effects = {
            'actor': pid,
            'origin': (r,c),
            'targets': targets.copy(),
            'attacked_home': [],  # list of (defender_id, pos)
            'replaced': [],       # list of positions where enemy piece was replaced
            'created': []         # list of positions where new pieces created (empty->new)
        }

        # For each target, apply rules
        for (tr,tc) in targets:
            # check if it's enemy home
            home_owner = self.is_player_home(tr,tc)
            if home_owner is not None and home_owner != pid:
                # attack enemy player for 1 damage, do not convert that cell
                defender = self.players[home_owner]
                defender.life -= 1
                effects['attacked_home'].append((home_owner, (tr,tc)))
                continue
            prev_owner = self.get_owner_at(tr,tc)
            # if prev_owner is not None and prev_owner != pid:
            #     # 敌方棋子 -> 清空，不创建自己的棋子
            #     self.remove_piece(tr, tc)
            #     effects['replaced'].append((tr,tc))
            #     continue
            # else convert: if enemy piece -> replaced; if empty -> create; if enemy piece replaced -> count
            # create new piece of same kind as original? 规则中说“该棋子的所有移动终点格子变为该玩家的棋子” -> 用同种类棋子
            new_piece = Piece(pid, piece.kind, piece.level)
            new_piece.new_generated = True
            self.place_piece(tr,tc,new_piece)
            effects['created'].append((tr,tc))
            if prev_owner is not None and prev_owner != pid:
                effects['replaced'].append((tr,tc))
        return effects

# ---------------------------
# 游戏控制与渲染
# ---------------------------

class Game:
    def __init__(self, n=BOARD_N, pieces_per_side=INITIAL_PIECES_PER_SIDE, ai_player=2):
        pygame.init()
        self.n = n
        self.cell = CELL_SIZE
        self.margin = MARGIN
        self.board_px = n * (self.cell + self.margin) + self.margin
        self.width = self.board_px + WINDOW_PADDING
        self.height = max(self.board_px, 300)
        self.screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption("骰子象棋")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Microsoft YaHei", 18)
        self.bigfont = pygame.font.SysFont("Microsoft YaHei", 36, bold=True)
        self.current_acted = False

        # players
        self.players: Dict[int, Player] = {
            1: Player(1, RED, INITIAL_LIFE),
            2: Player(2, BLUE, INITIAL_LIFE)
        }
        self.board = Board(n, self.players)

        # game state
        self.current_player = 1
        self.selected: Optional[Tuple[int,int]] = None  # selected own piece coordinates
        self.highlight_valid_targets: List[Tuple[int,int]] = []
        self.anim_effects = []  # simple queue of animations to show (list of dicts)
        self.game_over = False
        self.winner: Optional[int] = None

        # initialize pieces/homes randomly
        self.setup_random(pieces_per_side)
        
        self.ai_player = ai_player   # 指定哪个玩家由AI控制
        self.ai_think_frame = 0

        self.last_move_grid = (1, -1, 0) # level, c, r
        self.moving = False

    def ai_take_turn(self):
        """二步搜索 AI（自己动作 -> 对手可能动作 -> 评分）"""
        import copy

        def score_board(board: Board, players: Dict[int, Player], pid: int) -> int:
            """简单评分函数：棋子数量 + home 攻击 + 生命值权重"""
            opponent = 2 if pid == 1 else 1
            score = 0
            for r in range(board.n):
                for c in range(board.n):
                    piece = board.grid[r][c]
                    home_owner = board.is_player_home(r,c)
                    if piece and piece.owner == pid:
                        score += 1
                    if piece and piece.owner == opponent:
                        score -= 1
                    if home_owner == opponent:
                        score += 100
            # 生命值权重
            score += players[pid].life * 3
            score -= players[opponent].life * 10
            return score

        def minimax(board: Board, players: Dict[int, Player], pid: int, depth: int, alpha: int = -float('inf'), beta: int = float('inf')) -> int:
            """递归二步搜索，AI 最大化，自身动作为 max，对手动作为 min"""
            if depth == 0:
                return score_board(board, players, self.ai_player)

            opponent = 2 if pid == 1 else 1
            pieces = board.find_piece_cells(pid)
            if not pieces:
                return score_board(board, players, self.ai_player)

            if pid == self.ai_player:
                best_score = -9999
                for r, c in pieces:
                    # 生成目标位置（原代码中的targets未实际使用，这里保留原结构）
                    targets = board.get_valid_targets(r, c)
                    
                    # 模拟移动
                    sim_board = copy.deepcopy(board)
                    sim_players = {p: copy.deepcopy(pl) for p, pl in players.items()}
                    sim_board.assimilate(r, c, type('SimGame', (), {'players': sim_players})())
                    
                    # 递归搜索
                    score = minimax(sim_board, sim_players, opponent, depth-1, alpha, beta)
                    
                    # 更新最优值和alpha值
                    best_score = max(best_score, score)
                    alpha = max(alpha, best_score)
                    
                    # Alpha-Beta剪枝
                    if beta <= alpha:
                        break  # 剪枝：停止搜索后续分支
                
                return best_score

            # 对手玩家（最小化方）
            else:
                best_score = 9999
                for r, c in pieces:
                    targets = board.get_valid_targets(r, c)
                    
                    sim_board = copy.deepcopy(board)
                    sim_players = {p: copy.deepcopy(pl) for p, pl in players.items()}
                    sim_board.assimilate(r, c, type('SimGame', (), {'players': sim_players})())
                    
                    score = minimax(sim_board, sim_players, self.ai_player, depth-1, alpha, beta)
                    
                    best_score = min(best_score, score)
                    beta = min(beta, best_score)
                    
                    if beta <= alpha:
                        break
                
                return best_score

        # 主逻辑：枚举 AI 所有可行动作，选择最优
        best_score = -9999
        best_move = None
        pieces = self.board.find_piece_cells(self.ai_player)

        print("AI", self.ai_player)
        print(pieces)
        print(len(pieces))
        print(self.players[self.ai_player].max_next_level)
        for r,c in pieces:
            targets = self.board.get_valid_targets(r,c)
            print((r,c), self.board.grid[r][c].level >= self.players[self.ai_player].max_next_level, self.board.grid[r][c].level, self.players[self.ai_player].max_next_level, self.players[self.ai_player].max_level_dict)
            if self.board.grid[r][c].level >= self.players[self.ai_player].max_next_level:
                continue
            # print((r,c))
            sim_board = copy.deepcopy(self.board)
            sim_players = {pid: copy.deepcopy(pl) for pid,pl in self.players.items()}
            sim_board.assimilate(r,c, type('SimGame', (), {'players': sim_players})())
            score = minimax(sim_board, sim_players, 1 if self.ai_player==2 else 2, depth=2)
            if score > best_score or (score==best_score and random.random()<0.5):
                best_score = score
                best_move = (r,c)
        # print("best", best_move)

        return best_move

    def setup_random(self, pieces_per_side):
        # place homes first so we don't accidentally put pieces there
        # forbid = set()
        # # place players' homes at random empty cells (not same cell)
        # for pid in self.players:
        #     r,c = random.randrange(0,self.n), random.randrange(0,self.n)
        #     # ensure distinct and not overlapping with other player home
        #     while (r,c) in forbid:
        #         r,c = random.randrange(0,self.n), random.randrange(0,self.n)
        #     self.players[pid].home = Pos(r,c)
        #     forbid.add((r,c))

        self.players[1].home = Pos(7,3)
        self.players[2].home = Pos(0,4)
        self.board.place_piece(7,0, Piece(1, '车', 0))
        self.board.place_piece(7,1, Piece(1, '马', 0))
        self.board.place_piece(7,2, Piece(1, '象', 0))
        self.board.place_piece(7,4, Piece(1, '后', 0))
        self.board.place_piece(7,5, Piece(1, '象', 0))
        self.board.place_piece(7,6, Piece(1, '马', 0))
        self.board.place_piece(7,7, Piece(1, '车', 0))

        self.board.place_piece(0,0, Piece(2, '车', 0))
        self.board.place_piece(0,1, Piece(2, '马', 0))
        self.board.place_piece(0,2, Piece(2, '象', 0))
        self.board.place_piece(0,3, Piece(2, '后', 0))
        self.board.place_piece(0,5, Piece(2, '象', 0))
        self.board.place_piece(0,6, Piece(2, '马', 0))
        self.board.place_piece(0,7, Piece(2, '车', 0))

        # place pieces randomly, equal per side
        # kinds distributed randomly between K and R
        # attempts = 0
        # num_of_knights = max(2, pieces_per_side*0.25)
        # num_of_rooks = pieces_per_side - num_of_knights
        # kind_list = ['马'] * num_of_knights + ['车'] * num_of_rooks
        # for pid in self.players:
        #     placed = 0
        #     while placed < pieces_per_side and attempts < 1000:
        #         attempts += 1
        #         r,c = random.randrange(0,self.n), random.randrange(0,self.n)
        #         if (r,c) in forbid:
        #             continue
        #         if self.board.grid[r][c] is not None:
        #             continue
        #         # also avoid placing piece on other player's home
        #         if self.players[1].home and (r,c) == self.players[1].home.tuple():
        #             continue
        #         if self.players[2].home and (r,c) == self.players[2].home.tuple():
        #             continue
        #         kind = kind_list[placed]
        #         self.board.place_piece(r,c, Piece(pid, kind, 0))
        #         placed += 1

        # Safety: if some pieces couldn't be placed, that's okay.

    # ---------- drawing helpers ----------
    def coord_to_rect(self, r, c) -> pygame.Rect:
        x = self.margin + c*(self.cell + self.margin)
        y = self.margin + r*(self.cell + self.margin)
        return pygame.Rect(x, y, self.cell, self.cell)

    def draw_board(self):
        # background
        self.screen.fill(GRAY)
        grid_origin_x = self.margin
        grid_origin_y = self.margin
        # board background
        board_rect = pygame.Rect(grid_origin_x, grid_origin_y, self.board_px, self.board_px)
        pygame.draw.rect(self.screen, BLACK, board_rect, border_radius=6)

        # draw cells
        for r in range(self.n):
            for c in range(self.n):
                rect = self.coord_to_rect(r,c)
                # base color
                base = WHITE if (r+c)%2==0 else (235,235,235)
                pygame.draw.rect(self.screen, base, rect)
                # draw piece if any
                piece = self.board.grid[r][c]
                if piece:
                    center = rect.center
                    radius = int(self.cell*0.36)
                    color = RED if piece.owner == 1 else BLUE
                    pygame.draw.circle(self.screen, color, center, radius)
                    # inner kind mark
                    small = self.font.render(f"{piece.kind}{piece.level}", True, WHITE)
                    txt_rect = small.get_rect(center=center)
                    self.screen.blit(small, txt_rect)
                # draw home marker if any
                home_owner = self.board.is_player_home(r,c)
                if home_owner:
                    # small square in corner or star
                    rect_inner = rect.inflate(-self.cell//3, -self.cell//3)
                    pygame.draw.rect(self.screen, self.players[home_owner].color, rect_inner, border_radius=4)
                    label = self.font.render("Home", True, WHITE)
                    lr = label.get_rect(center=rect_inner.center)
                    self.screen.blit(label, lr)

                # highlight selected piece
                if self.selected and (r,c) == self.selected:
                    pygame.draw.rect(self.screen, YELLOW, rect, width=HIGHLIGHT_THICKNESS)

                # highlight valid targets
                if (r,c) in self.highlight_valid_targets:
                    pygame.draw.rect(self.screen, GREEN, rect, width=HIGHLIGHT_THICKNESS)

        # Draw grid lines (optional)
        # for i in range(self.n+1):
        #     x = grid_origin_x + i*(self.cell + self.margin)
        #     pygame.draw.line(self.screen, BLACK, (x,grid_origin_y), (x, grid_origin_y + self.board_px))

    def draw_status(self):
        # right side panel for status
        panel_x = self.board_px + 20
        x = panel_x
        y = 20
        # Title
        title = self.bigfont.render("同化棋盘", True, BLACK)
        self.screen.blit(title, (x, y))
        y += 50
        # Current turn
        turn_txt = self.font.render(f"当前回合： 玩家 {self.current_player}", True, BLACK)
        self.screen.blit(turn_txt, (x, y))
        y += 30

        # Players info
        for pid in [1,2]:
            pl = self.players[pid]
            life_txt = self.font.render(f"玩家 {pid} 生命值: {pl.life}", True, BLACK)
            self.screen.blit(life_txt, (x, y))
            # drawn color box
            pygame.draw.rect(self.screen, pl.color, pygame.Rect(x+160, y, 40, 16))
            y += 26
            home = pl.home.tuple() if pl.home else None
            home_txt = self.font.render(f"所在格: {home}", True, BLACK)
            self.screen.blit(home_txt, (x, y))
            y += 30

        y += 10
        hint = self.font.render("点击你的一枚棋子以同化其所有合法终点。", True, BLACK)
        self.screen.blit(hint, (x, y))
        y += 24
        hint2 = self.font.render("若同化命中敌方所在格，则造成1点伤害（不改变该格）。", True, BLACK)
        self.screen.blit(hint2, (x, y))

        # If game over
        if self.game_over:
            y += 40
            over_txt = self.bigfont.render(f"玩家 {self.winner} 获胜！", True, BLACK)
            self.screen.blit(over_txt, (x, y))

    # ---------- event handling ----------
    def pos_from_mouse(self, mx, my) -> Optional[Tuple[int,int]]:
        # if in grid area:
        if mx < self.board_px + self.margin and my < self.board_px + self.margin:
            # convert
            c = (mx - self.margin) // (self.cell + self.margin)
            r = (my - self.margin) // (self.cell + self.margin)
            if 0 <= r < self.n and 0 <= c < self.n:
                return (r,c)
        return None

    def auto_move(self):
        # print(self.last_move_grid)
        for level in range(self.last_move_grid[0], 7):
            for c in range(self.n):
                for r in range(self.n):
                    if level == self.last_move_grid[0] and(c < self.last_move_grid[1] or (c == self.last_move_grid[1] and r <= self.last_move_grid[2])):
                        continue
                    # piece = self.board.grid[r][c]
                    # if c == 0 and r == 0:
                    #     print(level, r, c, self.current_player)
                    #     if piece:
                    #         print(piece.level, piece.new_generated)
                    #     print(piece and piece.level == level and not piece.new_generated)
                    piece = self.board.grid[r][c]
                    # if piece and piece.level == level:
                        # print(level, r, c, self.current_player)
                        # print(piece.level, piece.new_generated)
                    if piece and piece.level == level and not piece.new_generated:
                        effects = self.board.get_valid_targets(r, c)  # 只计算目标，不修改棋盘
                        if len(effects) <= 0:
                            continue
                        self.anim_effects.append({
                            'type': 'assimilate',
                            'origin': (r, c),
                            'targets': effects,
                            'actor': self.current_player,
                            'frame': 0,      
                            'phase': 'shrink' # shrink->flash->apply
                        })
                        self.last_move_grid = (level, c, r)
                        self.moving = True
                        return
        
        for key in self.players[1].max_level_dict.keys():
            self.players[1].max_level_dict[key] = -1
            self.players[2].max_level_dict[key] = -1
        for c in range(self.n):
            for r in range(self.n):
                piece = self.board.grid[r][c]
                if piece:
                    piece.new_generated = False
                    self.players[piece.owner].max_level_dict[piece.kind] = max(self.players[piece.owner].max_level_dict[piece.kind], piece.level)
        
        for player_id in range(1, 3):
            player = self.players[player_id]
            for key in self.players[1].max_level_dict.keys():
                if player.max_level_dict[key] == -1:
                    player.max_level_dict[key] = 6
            player.max_next_level = max(player.max_next_level, min([l for l in player.max_level_dict.values()]) + 1)

        self.last_move_grid = (1, -1, 0)
        self.current_player = 1
        # self.ai_player = self.current_player
        self.ai_think_frame = 0


    def click_cell(self, r:int, c:int):
        if self.game_over:
            return
        cell_piece = self.board.grid[r][c]
        home_at = self.board.is_player_home(r,c)
        # if self.current_player == self.ai_player:
        #     if cell_piece and cell_piece.owner == self.current_player:
        #         self.selected = (r,c)
        #         self.highlight_valid_targets = self.board.get_valid_targets(r,c)
        #         origin_r, origin_c = self.selected
        #         # 将同化动作加入动画队列，而不是立刻改变棋盘
        #         effects = self.board.get_valid_targets(origin_r, origin_c)  # 只计算目标，不修改棋盘
        #         self.anim_effects.append({
        #             'type': 'assimilate',
        #             'origin': (origin_r, origin_c),
        #             'targets': effects,
        #             'actor': self.current_player,
        #             'frame': 0,       # 动画帧计数
        #             'phase': 'shrink' # shrink->flash->apply
        #         })
        #         self.selected = None
        #         self.highlight_valid_targets = []
        #         self.current_acted = True
        #         # self.current_player = 2 if self.current_player == 1 else 1
        #         return
        #     return

        # 玩家选择自己棋子
        player = self.players[self.current_player]
        if cell_piece and cell_piece.owner == self.current_player:
            # self.selected = (r,c)
            # self.highlight_valid_targets = self.board.get_valid_targets(r,c)

            if cell_piece and cell_piece.level < player.max_next_level:
                cell_piece.increase_level()
                player.max_level_dict[cell_piece.kind] = max(player.max_level_dict[cell_piece.kind], cell_piece.level)
                player.max_next_level = max(player.max_next_level, min([l for l in player.max_level_dict.values()]) + 1)
                self.current_player += 1
                # if self.current_player < 3:
                    # self.ai_player = self.current_player
                self.ai_think_frame = 0
                # if self.current_player == 3:
                #     self.auto_move()
                #     self.current_player = 1
            return

        # 点击合法目标
        # if self.selected and (r,c) in self.highlight_valid_targets:
        #     origin_r, origin_c = self.selected
        #     # 将同化动作加入动画队列，而不是立刻改变棋盘
        #     effects = self.board.get_valid_targets(origin_r, origin_c)  # 只计算目标，不修改棋盘
        #     self.anim_effects.append({
        #         'type': 'assimilate',
        #         'origin': (origin_r, origin_c),
        #         'targets': effects,
        #         'actor': self.current_player,
        #         'frame': 0,       # 动画帧计数
        #         'phase': 'shrink' # shrink->flash->apply
        #     })
        #     self.selected = None
        #     self.highlight_valid_targets = []
        #     self.current_acted = True
        #     # self.current_player = 2 if self.current_player == 1 else 1
        #     return

    def check_game_over(self) -> bool:
        # check life
        alive = [pid for pid,pl in self.players.items() if pl.is_alive()]
        if len(alive) == 1:
            self.game_over = True
            self.winner = alive[0]
            return True
        # in unlikely event both dead or both alive -> no
        if all(not pl.is_alive() for pl in self.players.values()):
            self.game_over = True
            self.winner = None
            return True
        return False

    # ---------- main loop ----------
    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    pos = pygame.mouse.get_pos()
                    gridpos = self.pos_from_mouse(*pos)
                    if gridpos and self.current_player < 3:
                        r,c = gridpos
                        self.click_cell(r,c)
                elif event.type == pygame.KEYDOWN:
                    # simple restart
                    if event.key == pygame.K_r:
                        self.__init__(self.n)
            # print(self.current_player, self.moving)
            if self.current_player == 3 and not self.moving:
                self.auto_move()
            # Update (animations)
            self.update_animations()

            # Render
            self.draw_board()
            self.draw_status()
            self.draw_animations()

            # 如果轮到AI玩家
            if not self.game_over and self.current_player == self.ai_player:
                self.ai_think_frame += 1
                if self.ai_think_frame == 1:
                    target = self.ai_take_turn()
                    # if target is None:
                    #     self.game_over = True
                    #     self.winner = 3 - self.current_player
                    #     continue
                    if target:
                        print("target", target)
                        r,c = target
                        self.click_cell(r,c) 
                    else:
                        self.current_player += 1
                        # if self.current_player < 3:
                        #     self.ai_player = self.current_player
                        self.ai_think_frame = 0

            pygame.display.flip()

        pygame.quit()

    # ---------- animations (very simple) ----------
    def update_animations(self):
        for anim in self.anim_effects:
            if anim['type'] == 'assimilate':
                anim['frame'] += 1
                # 阶段切换
                if anim['phase'] == 'shrink' and anim['frame'] > 6:  # 缩小动画 6 帧
                    anim['phase'] = 'flash'
                    anim['frame'] = 0
                    # 播放消失音效
                    if hasattr(self,'sound_assimilate'): self.sound_assimilate.play()
                elif anim['phase'] == 'flash' and anim['frame'] > 6:  # 终点格闪烁动画
                    anim['phase'] = 'apply'
                elif anim['phase'] == 'apply':
                    # 真正执行同化棋子变化
                    effects = self.board.assimilate(anim['origin'][0], anim['origin'][1], self)
                    self.moving = False
                    # 清除动画
                    anim['done'] = True
                    # 切换玩家或AI
                    if not self.check_game_over() and self.current_acted:
                        self.current_acted = False 
                        # self.current_player = 2 if self.current_player == 1 else 1
                        # self.ai_player = self.current_player
                        self.ai_think_frame = 0
                        # 如果AI轮到行动
                        # if self.current_player == self.ai_player:
                        #     pygame.time.set_timer(pygame.USEREVENT, 300)  # 延迟执行AI

        self.anim_effects = [a for a in self.anim_effects if not a.get('done', False)]

    def draw_animations(self):
        for anim in self.anim_effects:
            if anim['type'] != 'assimilate': continue
            origin = anim['origin']
            targets = anim['targets']
            frame = anim['frame']
            phase = anim['phase']

            # origin 缩小动画
            if phase == 'shrink':
                r,c = origin
                piece = self.board.grid[r][c]
                if piece:
                    rect = self.coord_to_rect(r,c)
                    ratio = max(0.1, 1 - frame/6)
                    radius = int(self.cell*0.36*ratio)
                    center = rect.center
                    color = RED if piece.owner == self.current_player else BLUE
                    pygame.draw.circle(self.screen, color, center, radius)
            # targets 闪烁动画
            elif phase == 'flash':
                alpha = int(255 * (frame/6))
                surf = pygame.Surface((self.cell, self.cell), pygame.SRCALPHA)
                surf.fill((0,255,0, alpha))
                for tr,tc in targets:
                    rect = self.coord_to_rect(tr,tc)
                    self.screen.blit(surf, rect.topleft)


# ---------------------------
# main entry
# ---------------------------
def main():
    # You can tweak board size and initial pieces here:
    game = Game(n=BOARD_N, pieces_per_side=INITIAL_PIECES_PER_SIDE)
    game.run()

if __name__ == "__main__":
    main()
