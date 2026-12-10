import builtins
import collections
import collections.abc
from itertools import combinations
import math
import random
import tkinter as tk
from tkinter import messagebox, ttk

# Compatibility shims for older Python 2-era `blackjack` package on Python 3.10+
for _attr in ("MutableMapping", "MutableSet"):
    if not hasattr(collections, _attr):
        setattr(collections, _attr, getattr(collections.abc, _attr))

if not hasattr(builtins, "cmp"):
    def _cmp(a, b):
        return (a > b) - (a < b)
    builtins.cmp = _cmp

from blackjack import BJ, Deck


# ==============================================================================
# SHARED CASINO BANKROLL & STYLING CONSTANTS
# ==============================================================================
BG_DARK = "#071f13"
FELT_GREEN = "#14532d"
FELT_LIGHT = "#166534"
GOLD = "#facc15"
GOLD_DIM = "#ca8a04"
CREAM = "#fefce8"
MUTED_TEXT = "#bbf7d0"
CARD_BG = "#ffffff"
CARD_BACK = "#1e3a8a"
ROULETTE_RED = "#b91c1c"
ROULETTE_BLACK = "#18181b"
ROULETTE_GREEN = "#15803d"

RED_NUMBERS = {
    1, 3, 5, 7, 9, 12, 14, 16, 18,
    19, 21, 23, 25, 27, 30, 32, 34, 36,
}

EUROPEAN_WHEEL_ORDER = [
    0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10,
    5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26,
]

RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
RANK_VALUE = {r: idx + 2 for idx, r in enumerate(RANKS)}
SUITS = ["♠", "♥", "♦", "♣"]

SLOT_SYMBOLS = [
    ("7", "#ef4444", 25),
    ("★", "#facc15", 12),
    ("♦", "#f87171", 8),
    ("♥", "#fb7185", 8),
    ("♠", "#e5e7eb", 6),
    ("♣", "#d1d5db", 6),
    ("BAR", "#38bdf8", 4),
]

DEFAULT_KEYBINDS = {
    "blackjack": {
        "deal": "d",
        "hit": "h",
        "stand": "s",
        "raise_bet": "equal",
        "lower_bet": "minus",
    },
    "roulette": {
        "spin": "space",
        "clear_bets": "c",
        "raise_bet": "equal",
        "lower_bet": "minus",
    },
    "holdem": {
        "deal": "d",
        "check_call": "c",
        "bet_raise": "b",
        "fold": "f",
        "raise_bet": "equal",
        "lower_bet": "minus",
    },
    "poker": {
        "deal": "d",
        "check_call": "c",
        "bet_raise": "b",
        "draw": "w",
        "fold": "f",
        "raise_bet": "equal",
        "lower_bet": "minus",
    },
    "slots": {
        "spin": "space",
        "raise_bet": "equal",
        "lower_bet": "minus",
    },
    "coinflip": {
        "flip_heads": "h",
        "flip_tails": "t",
        "raise_bet": "equal",
        "lower_bet": "minus",
    },
}

ACTION_LABELS = {
    "deal": "Deal / New Hand",
    "hit": "Hit",
    "stand": "Stand",
    "check_call": "Check / Call",
    "bet_raise": "Bet / Raise",
    "draw": "Draw Cards",
    "fold": "Fold",
    "spin": "Spin",
    "clear_bets": "Clear Bets",
    "flip_heads": "Flip Heads",
    "flip_tails": "Flip Tails",
    "raise_bet": "Raise Bet by $X",
    "lower_bet": "Lower Bet by $X",
}

RESET_DIFFICULTIES = {
    "easy": {
        "label": "Easy",
        "target_hits": 2,
        "zone_width": 0.24,
        "speed": 0.022,
    },
    "medium": {
        "label": "Medium",
        "target_hits": 4,
        "zone_width": 0.16,
        "speed": 0.036,
    },
    "hard": {
        "label": "Hard",
        "target_hits": 6,
        "zone_width": 0.11,
        "speed": 0.052,
    },
}


def roulette_color(num: int) -> str:
    if num == 0:
        return ROULETTE_GREEN
    return ROULETTE_RED if num in RED_NUMBERS else ROULETTE_BLACK


def make_shuffled_deck(num_decks: int = 1) -> list[str]:
    cards = [f"{r}{s}" for _ in range(num_decks) for s in SUITS for r in RANKS]
    random.shuffle(cards)
    return cards


# ==============================================================================
# POKER HAND EVALUATORS (5-CARD & 7-CARD HOLD'EM)
# ==============================================================================
def evaluate_five_card_hand(cards: list[str]) -> tuple[tuple, str]:
    """Evaluates a 5-card hand and returns ((category_rank, tiebreakers...), label)."""
    parsed = []
    for c in cards:
        suit = c[-1]
        rank_str = c[:-1]
        parsed.append((RANK_VALUE[rank_str], suit, rank_str))

    values_desc = sorted([v for v, _, _ in parsed], reverse=True)
    suits = [s for _, s, _ in parsed]
    is_flush = len(set(suits)) == 1

    uniq_vals = sorted(set(values_desc), reverse=True)
    is_straight = False
    straight_high = 0
    if len(uniq_vals) == 5:
        if uniq_vals[0] - uniq_vals[4] == 4:
            is_straight = True
            straight_high = uniq_vals[0]
        elif uniq_vals == [14, 5, 4, 3, 2]:
            is_straight = True
            straight_high = 5

    freq_groups = sorted(
        ((values_desc.count(v), v) for v in set(values_desc)),
        key=lambda item: (item[0], item[1]),
        reverse=True,
    )

    if is_straight and is_flush:
        if straight_high == 14:
            return (9, 14), "Royal Flush"
        return (8, straight_high), f"Straight Flush ({RANKS[straight_high - 2]}-high)"

    if freq_groups[0][0] == 4:
        quad_v = freq_groups[0][1]
        kicker_v = freq_groups[1][1]
        return (7, quad_v, kicker_v), f"Four of a Kind ({RANKS[quad_v - 2]}s)"

    if freq_groups[0][0] == 3 and freq_groups[1][0] == 2:
        trips_v = freq_groups[0][1]
        pair_v = freq_groups[1][1]
        return (6, trips_v, pair_v), f"Full House ({RANKS[trips_v - 2]}s full of {RANKS[pair_v - 2]}s)"

    if is_flush:
        return (5, *values_desc), f"Flush ({RANKS[values_desc[0] - 2]}-high)"

    if is_straight:
        return (4, straight_high), f"Straight ({RANKS[straight_high - 2]}-high)"

    if freq_groups[0][0] == 3:
        trips_v = freq_groups[0][1]
        kickers = [v for v in values_desc if v != trips_v]
        return (3, trips_v, *kickers), f"Three of a Kind ({RANKS[trips_v - 2]}s)"

    if freq_groups[0][0] == 2 and freq_groups[1][0] == 2:
        high_p = max(freq_groups[0][1], freq_groups[1][1])
        low_p = min(freq_groups[0][1], freq_groups[1][1])
        kicker_v = freq_groups[2][1]
        return (2, high_p, low_p, kicker_v), f"Two Pair ({RANKS[high_p - 2]}s & {RANKS[low_p - 2]}s)"

    if freq_groups[0][0] == 2:
        pair_v = freq_groups[0][1]
        kickers = [v for v in values_desc if v != pair_v]
        return (1, pair_v, *kickers), f"One Pair ({RANKS[pair_v - 2]}s)"

    return (0, *values_desc), f"High Card ({RANKS[values_desc[0] - 2]})"


def evaluate_best_seven_card_hand(cards: list[str]) -> tuple[tuple, str, list[str]]:
    """Finds the best 5-card combination out of 5 to 7 cards."""
    best_score = None
    best_label = ""
    best_five: list[str] = []
    for combo in combinations(cards, 5):
        combo_list = list(combo)
        score, label = evaluate_five_card_hand(combo_list)
        if best_score is None or score > best_score:
            best_score = score
            best_label = label
            best_five = combo_list
    return best_score or (0,), best_label, best_five


# ==============================================================================
# BLACKJACK ENGINE (`blackjack.BJ` + `blackjack.Deck`)
# ==============================================================================
class BlackjackEngine:
    """Game engine using `blackjack.BJ` (hand history) and `blackjack.Deck`."""

    def __init__(self, num_decks: int = 4):
        self.num_decks = num_decks
        self.current_bet = 50
        self.deck = Deck()
        self.player_bj = BJ()
        self.dealer_bj = BJ()
        self.player_hand = []
        self.dealer_hand = []
        self.round_over = True
        self.hide_dealer_hole_card = True
        self._shoe = []
        self._refill_shoe()

    def _refill_shoe(self) -> None:
        cards = make_shuffled_deck(self.num_decks)
        self.deck = Deck()
        for idx, card in enumerate(cards):
            self.deck[idx] = card
        self._shoe = list(cards)

    def _draw_card(self) -> str:
        if not self._shoe:
            self._refill_shoe()
        return self._shoe.pop(0)

    def _record_player_hand(self, card: str) -> None:
        self.player_hand.append(card)
        self.player_bj.add(list(self.player_hand))

    def _record_dealer_hand(self, card: str) -> None:
        self.dealer_hand.append(card)
        self.dealer_bj.add(list(self.dealer_hand))

    def start_round(self, bet: int, bankroll: int) -> tuple[str, int]:
        if bet <= 0 or bet > bankroll:
            raise ValueError(f"Enter a bet between $1 and ${bankroll:,}.")

        self.current_bet = bet
        bankroll -= bet
        self.player_bj = BJ()
        self.dealer_bj = BJ()
        self.player_hand = []
        self.dealer_hand = []
        self.round_over = False
        self.hide_dealer_hole_card = True

        if len(self._shoe) < 15:
            self._refill_shoe()

        self._record_player_hand(self._draw_card())
        self._record_dealer_hand(self._draw_card())
        self._record_player_hand(self._draw_card())
        self._record_dealer_hand(self._draw_card())

        if self.hand_value(self.player_hand) == 21:
            return self.stand(bankroll)
        return "Your turn — Hit or Stand.", bankroll

    def hit(self, bankroll: int) -> tuple[str, int]:
        if self.round_over:
            return "Round finished. Click 'DEAL' for a new round.", bankroll

        card = self._draw_card()
        self._record_player_hand(card)
        val = self.hand_value(self.player_hand)

        if val > 21:
            self.round_over = True
            self.hide_dealer_hole_card = False
            return f"Drew [{card}] — Bust with {val}! Dealer wins.", bankroll
        if val == 21:
            return self.stand(bankroll)
        return f"Drew [{card}] — Hand total: {val}.", bankroll

    def stand(self, bankroll: int) -> tuple[str, int]:
        if self.round_over:
            return "Round finished. Click 'DEAL' for a new round.", bankroll

        self.hide_dealer_hole_card = False
        while self.hand_value(self.dealer_hand) < 17:
            self._record_dealer_hand(self._draw_card())

        self.round_over = True
        return self._settle_round(bankroll)

    def _settle_round(self, bankroll: int) -> tuple[str, int]:
        p_val = self.hand_value(self.player_hand)
        d_val = self.hand_value(self.dealer_hand)

        player_natural_bj = len(self.player_hand) == 2 and p_val == 21
        dealer_natural_bj = len(self.dealer_hand) == 2 and d_val == 21

        if player_natural_bj and not dealer_natural_bj:
            payout = int(self.current_bet * 2.5)
            bankroll += payout
            return f"Blackjack! You win +${payout - self.current_bet:,}.", bankroll
        if dealer_natural_bj and not player_natural_bj:
            return f"Dealer Blackjack ({d_val}). You lose ${self.current_bet:,}.", bankroll
        if p_val > 21:
            return f"Bust ({p_val}). Dealer wins.", bankroll
        if d_val > 21:
            payout = self.current_bet * 2
            bankroll += payout
            return f"Dealer busts ({d_val})! You win +${self.current_bet:,}.", bankroll
        if p_val > d_val:
            payout = self.current_bet * 2
            bankroll += payout
            return f"You win +${self.current_bet:,}! ({p_val} vs {d_val})", bankroll
        if d_val > p_val:
            return f"Dealer wins ({d_val} vs {p_val}).", bankroll

        bankroll += self.current_bet
        return f"Push ({p_val} all). Bet of ${self.current_bet:,} returned.", bankroll

    @staticmethod
    def hand_value(cards: list) -> int:
        total = 0
        aces = 0
        for card in cards:
            rank = card[:-1] if len(card) > 1 and card[-1] in "♠♥♦♣" else card
            if rank in ("K", "Q", "J", "10"):
                total += 10
            elif rank == "A":
                total += 11
                aces += 1
            else:
                total += int(rank)
        while total > 21 and aces > 0:
            total -= 10
            aces -= 1
        return total


# ==============================================================================
# ROULETTE PAYOUT LOGIC
# ==============================================================================
def evaluate_bet(bet_type: str, target, winning_num: int) -> tuple[bool, int]:
    if bet_type == "straight":
        return (winning_num == target), 36
    if bet_type == "col1":
        return (winning_num != 0 and winning_num % 3 == 1), 3
    if bet_type == "col2":
        return (winning_num != 0 and winning_num % 3 == 2), 3
    if bet_type == "col3":
        return (winning_num != 0 and winning_num % 3 == 0), 3
    if bet_type == "doz1":
        return (1 <= winning_num <= 12), 3
    if bet_type == "doz2":
        return (13 <= winning_num <= 24), 3
    if bet_type == "doz3":
        return (25 <= winning_num <= 36), 3
    if bet_type == "low":
        return (1 <= winning_num <= 18), 2
    if bet_type == "high":
        return (19 <= winning_num <= 36), 2
    if bet_type == "even":
        return (winning_num != 0 and winning_num % 2 == 0), 2
    if bet_type == "odd":
        return (winning_num != 0 and winning_num % 2 == 1), 2
    if bet_type == "red":
        return (winning_num in RED_NUMBERS), 2
    if bet_type == "black":
        return (winning_num != 0 and winning_num not in RED_NUMBERS), 2
    return False, 0


# ==============================================================================
# SHARED CARD DRAWING & BET STEP HELPER
# ==============================================================================
def draw_playing_card(canvas: tk.Canvas, x: int, y: int, card_str: str | None, face_down: bool = False, highlight: bool = False):
    w, h = 76, 108
    r = 10
    fill = CARD_BACK if face_down else CARD_BG
    outline = "#fde047" if highlight else ("#93c5fd" if face_down else "#d1d5db")
    border_w = 3 if highlight else 2

    pts = [
        x + r, y, x + w - r, y, x + w, y, x + w, y + r,
        x + w, y + h - r, x + w, y + h, x + w - r, y + h, x + r, y + h,
        x, y + h, x, y + h - r, x, y + r, x, y,
    ]
    canvas.create_polygon(pts, smooth=True, fill=fill, outline=outline, width=border_w)

    if face_down or not card_str:
        canvas.create_rectangle(x + 8, y + 8, x + w - 8, y + h - 8, outline="#60a5fa", width=1)
        canvas.create_text(x + w // 2, y + h // 2, text="✦", fill="#93c5fd", font=("Helvetica", 20))
        return

    suit = card_str[-1] if len(card_str) > 1 and card_str[-1] in "♠♥♦♣" else ""
    rank = card_str[:-1] if suit else card_str
    color = "#dc2626" if suit in ("♥", "♦") else "#111827"

    canvas.create_text(x + 10, y + 14, text=rank, fill=color, font=("Helvetica", 12, "bold"), anchor="w")
    canvas.create_text(x + w // 2, y + h // 2 + 4, text=suit, fill=color, font=("Helvetica", 24))
    canvas.create_text(x + w - 10, y + h - 14, text=rank, fill=color, font=("Helvetica", 12, "bold"), anchor="e")


def adjust_entry_bet(entry: tk.Entry, delta: int, max_val: int | None = None):
    try:
        current = int(entry.get().strip())
    except ValueError:
        current = 0
    new_val = max(1, current + delta)
    if max_val is not None and max_val > 0:
        new_val = min(new_val, max_val)
    entry.delete(0, tk.END)
    entry.insert(0, str(new_val))


# ==============================================================================
# SKILL-BASED BANKROLL RESET MINIGAME DIALOG
# ==============================================================================
class BankrollResetMinigame(tk.Toplevel):
    """Skill timing minigame: stop the moving marker inside the target zone."""

    def __init__(self, parent, difficulty_key: str, on_success):
        super().__init__(parent)
        self.title("Bankroll Reset Challenge")
        self.geometry("520x270")
        self.resizable(False, False)
        self.configure(bg=BG_DARK)
        self.transient(parent)
        self.grab_set()

        cfg = RESET_DIFFICULTIES.get(difficulty_key, RESET_DIFFICULTIES["hard"])
        self.diff_label = cfg["label"]
        self.target_hits = cfg["target_hits"]
        self.zone_width = cfg["zone_width"]
        self.speed = cfg["speed"]
        self.on_success = on_success

        self.hits = 0
        self.pos = 0.0
        self.direction = 1.0
        self.zone_center = 0.5
        self.running = True
        self._after_id = None

        self._build_ui()
        self._randomize_zone()
        self.bind("<space>", self._on_trigger)
        self.bind("<Return>", self._on_trigger)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._tick()

    def _build_ui(self):
        tk.Label(
            self,
            text=f"SKILL RESET CHALLENGE  [{self.diff_label.upper()}]",
            bg=BG_DARK,
            fg=GOLD,
            font=("Georgia", 14, "bold"),
        ).pack(pady=(14, 4))

        self.info_var = tk.StringVar(
            value=f"Hit the gold target zone {self.target_hits} time(s) in a row to reset bankroll to $1,000!"
        )
        tk.Label(
            self,
            textvariable=self.info_var,
            bg=BG_DARK,
            fg=CREAM,
            font=("Helvetica", 10),
        ).pack(pady=(0, 8))

        self.progress_var = tk.StringVar(value=f"Streak: 0 / {self.target_hits}")
        tk.Label(
            self,
            textvariable=self.progress_var,
            bg=BG_DARK,
            fg="#fde047",
            font=("Helvetica", 11, "bold"),
        ).pack()

        self.track = tk.Canvas(
            self,
            width=450,
            height=64,
            bg="#052e16",
            highlightthickness=2,
            highlightbackground=GOLD_DIM,
        )
        self.track.pack(pady=12)

        btn_row = tk.Frame(self, bg=BG_DARK)
        btn_row.pack(pady=4)

        self.hit_btn = tk.Button(
            btn_row,
            text="STOP / HIT (SPACE)",
            bg=GOLD,
            fg="#111827",
            font=("Helvetica", 11, "bold"),
            padx=18,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self._on_trigger,
        )
        self.hit_btn.pack(side="left", padx=6)

        tk.Button(
            btn_row,
            text="Cancel",
            bg="#374151",
            fg=CREAM,
            font=("Helvetica", 10, "bold"),
            padx=12,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self._close,
        ).pack(side="left", padx=6)

    def _randomize_zone(self):
        half = self.zone_width / 2.0
        self.zone_center = random.uniform(half + 0.06, 1.0 - half - 0.06)

    def _tick(self):
        if not self.running:
            return
        self.pos += self.direction * self.speed
        if self.pos >= 1.0:
            self.pos = 1.0
            self.direction = -1.0
        elif self.pos <= 0.0:
            self.pos = 0.0
            self.direction = 1.0

        self._draw_track()
        self._after_id = self.after(16, self._tick)

    def _draw_track(self):
        self.track.delete("all")
        w, _h = 450, 64
        pad = 16
        span = w - pad * 2

        self.track.create_rectangle(pad, 20, pad + span, 44, fill="#14532d", outline="#86efac")

        half = self.zone_width / 2.0
        z1 = pad + max(0.0, self.zone_center - half) * span
        z2 = pad + min(1.0, self.zone_center + half) * span
        self.track.create_rectangle(z1, 12, z2, 52, fill="#ca8a04", outline="#fde047", width=2)

        mx = pad + self.pos * span
        self.track.create_rectangle(mx - 4, 6, mx + 4, 58, fill="#ffffff", outline="#ef4444", width=2)

    def _on_trigger(self, _event=None):
        if not self.running:
            return
        half = self.zone_width / 2.0
        if abs(self.pos - self.zone_center) <= half:
            self.hits += 1
            self.progress_var.set(f"Streak: {self.hits} / {self.target_hits}")
            if self.hits >= self.target_hits:
                self.running = False
                if self._after_id:
                    self.after_cancel(self._after_id)
                self.info_var.set("Challenge passed! Bankroll reset to $1,000.")
                self.after(250, self._complete_success)
            else:
                self._randomize_zone()
                self.info_var.set(f"Nice hit! {self.target_hits - self.hits} more to go.")
        else:
            self.hits = 0
            self.progress_var.set(f"Streak: 0 / {self.target_hits}")
            self._randomize_zone()
            self.info_var.set("Missed target zone! Streak reset to 0.")

    def _complete_success(self):
        self.on_success()
        self._close()

    def _close(self):
        self.running = False
        if self._after_id:
            self.after_cancel(self._after_id)
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


# ==============================================================================
# KEYBOARD CONTROLS CONFIGURATION WINDOW (OPENED FROM MAIN MENU)
# ==============================================================================
class KeybindConfigWindow(tk.Toplevel):
    """Per-game keybind configurator and bet-step ($X) settings."""

    GAME_TABS = [
        ("blackjack", "Blackjack"),
        ("roulette", "European Roulette"),
        ("holdem", "Texas Hold'em"),
        ("poker", "Five-Card Draw"),
        ("slots", "Slot Machine"),
        ("coinflip", "Coin Flip"),
    ]

    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.title("Keyboard Controls & Keybinds")
        self.geometry("620x460")
        self.configure(bg=BG_DARK)
        self.transient(parent)

        self._listening_target: tuple[str, str, tk.Button, tk.Label] | None = None
        self._key_buttons: dict[tuple[str, str], tk.Label] = {}

        self._build_ui()
        self.bind("<KeyPress>", self._capture_key, add="+")

    def _build_ui(self):
        top = tk.Frame(self, bg="#052e16", padx=14, pady=10)
        top.pack(fill="x")

        tk.Label(
            top,
            text="KEYBOARD CONTROLS SETUP",
            bg="#052e16",
            fg=GOLD,
            font=("Georgia", 13, "bold"),
        ).pack(side="left")

        step_frame = tk.Frame(top, bg="#052e16")
        step_frame.pack(side="right")

        tk.Label(
            step_frame,
            text="Bet Step ($X):",
            bg="#052e16",
            fg=CREAM,
            font=("Helvetica", 10, "bold"),
        ).pack(side="left", padx=(0, 6))

        self.step_var = tk.StringVar(value=str(self.controller.bet_step))
        step_entry = tk.Entry(step_frame, textvariable=self.step_var, width=6, font=("Helvetica", 10, "bold"), justify="center")
        step_entry.pack(side="left")

        tk.Button(
            step_frame,
            text="Apply $X",
            bg=GOLD,
            fg="#111827",
            font=("Helvetica", 9, "bold"),
            padx=8,
            pady=2,
            bd=0,
            cursor="hand2",
            command=self._apply_step,
        ).pack(side="left", padx=(6, 0))

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=14, pady=10)

        for game_key, game_title in self.GAME_TABS:
            tab = tk.Frame(notebook, bg=FELT_GREEN, padx=16, pady=12)
            notebook.add(tab, text=game_title)

            actions = self.controller.keybinds.get(game_key, {})
            for row_idx, (act_key, current_key) in enumerate(actions.items()):
                label_txt = ACTION_LABELS.get(act_key, act_key)
                tk.Label(
                    tab,
                    text=label_txt,
                    bg=FELT_GREEN,
                    fg=CREAM,
                    font=("Helvetica", 11, "bold"),
                    anchor="w",
                ).grid(row=row_idx, column=0, sticky="w", pady=6, padx=(0, 20))

                key_disp = tk.Label(
                    tab,
                    text=f"[{current_key.upper()}]",
                    bg="#052e16",
                    fg="#fde047",
                    font=("Helvetica", 10, "bold"),
                    width=12,
                    pady=4,
                )
                key_disp.grid(row=row_idx, column=1, padx=8)

                btn = tk.Button(
                    tab,
                    text="Change Key",
                    bg=GOLD,
                    fg="#111827",
                    font=("Helvetica", 9, "bold"),
                    padx=10,
                    pady=4,
                    bd=0,
                    cursor="hand2",
                )
                btn.config(
                    command=lambda gk=game_key, ak=act_key, b=btn, lbl=key_disp: self._start_listen(gk, ak, b, lbl)
                )
                btn.grid(row=row_idx, column=2, padx=6)
                self._key_buttons[(game_key, act_key)] = key_disp

        bottom = tk.Frame(self, bg=BG_DARK, padx=14, pady=8)
        bottom.pack(fill="x")

        tk.Button(
            bottom,
            text="Restore Defaults",
            bg="#374151",
            fg=CREAM,
            font=("Helvetica", 10, "bold"),
            padx=12,
            pady=5,
            bd=0,
            cursor="hand2",
            command=self._restore_defaults,
        ).pack(side="left")

        tk.Button(
            bottom,
            text="Done",
            bg="#15803d",
            fg="#ffffff",
            font=("Helvetica", 10, "bold"),
            padx=16,
            pady=5,
            bd=0,
            cursor="hand2",
            command=self.destroy,
        ).pack(side="right")

    def _apply_step(self):
        try:
            val = int(self.step_var.get().strip())
            if val <= 0:
                raise ValueError()
        except ValueError:
            messagebox.showwarning("Invalid Step", "Enter a positive integer for Bet Step ($X).", parent=self)
            return
        self.controller.bet_step = val
        messagebox.showinfo("Saved", f"Bet adjustment step set to ${val:,}.", parent=self)

    def _start_listen(self, game_key: str, action_key: str, btn: tk.Button, lbl: tk.Label):
        self._listening_target = (game_key, action_key, btn, lbl)
        btn.config(text="Press key...", bg="#fde047")

    def _capture_key(self, event):
        if not self._listening_target:
            return
        game_key, action_key, btn, lbl = self._listening_target
        keysym = event.keysym.lower()
        if not keysym:
            return
        self.controller.keybinds[game_key][action_key] = keysym
        lbl.config(text=f"[{keysym.upper()}]")
        btn.config(text="Change Key", bg=GOLD)
        self._listening_target = None
        return "break"

    def _restore_defaults(self):
        self.controller.reset_keybinds_to_default()
        for (gk, ak), lbl in self._key_buttons.items():
            lbl.config(text=f"[{self.controller.keybinds[gk][ak].upper()}]")
        self.step_var.set(str(self.controller.bet_step))


# ==============================================================================
# MAIN MENU VIEW
# ==============================================================================
class MainMenuFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=BG_DARK)
        self.controller = controller

        hero = tk.Frame(self, bg=FELT_GREEN, highlightbackground=GOLD, highlightthickness=2, padx=38, pady=20)
        hero.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(
            hero,
            text="ROYAL FELT CASINO",
            bg=FELT_GREEN,
            fg=GOLD,
            font=("Georgia", 26, "bold"),
        ).pack()

        tk.Label(
            hero,
            text="Select a table or configure controls",
            bg=FELT_GREEN,
            fg=CREAM,
            font=("Helvetica", 11),
        ).pack(pady=(4, 12))

        btn_opts = {
            "font": ("Helvetica", 11, "bold"),
            "width": 30,
            "pady": 7,
            "bd": 0,
            "cursor": "hand2",
        }

        tk.Button(
            hero,
            text="♠  BLACKJACK 21",
            bg=GOLD,
            fg="#111827",
            activebackground="#fde047",
            command=lambda: controller.show_frame("blackjack"),
            **btn_opts,
        ).pack(pady=3)

        tk.Button(
            hero,
            text="🎡  EUROPEAN ROULETTE",
            bg="#991b1b",
            fg=CREAM,
            activebackground="#b91c1c",
            command=lambda: controller.show_frame("roulette"),
            **btn_opts,
        ).pack(pady=3)

        tk.Button(
            hero,
            text="🃏  TEXAS HOLD'EM (2-CARD HOLE)",
            bg="#0f766e",
            fg=CREAM,
            activebackground="#0d9488",
            command=lambda: controller.show_frame("holdem"),
            **btn_opts,
        ).pack(pady=3)

        tk.Button(
            hero,
            text="🂠  FIVE-CARD DRAW POKER",
            bg="#1d4ed8",
            fg=CREAM,
            activebackground="#2563eb",
            command=lambda: controller.show_frame("poker"),
            **btn_opts,
        ).pack(pady=3)

        tk.Button(
            hero,
            text="🎰  SLOT MACHINE (3 & 5 REELS)",
            bg="#7e22ce",
            fg=CREAM,
            activebackground="#9333ea",
            command=lambda: controller.show_frame("slots"),
            **btn_opts,
        ).pack(pady=3)

        tk.Button(
            hero,
            text="🪙  COIN FLIP (HEADS OR TAILS)",
            bg="#b45309",
            fg=CREAM,
            activebackground="#d97706",
            command=lambda: controller.show_frame("coinflip"),
            **btn_opts,
        ).pack(pady=3)

        tk.Button(
            hero,
            text="⌨  KEYBOARD CONTROLS",
            bg="#1e3a8a",
            fg=CREAM,
            activebackground="#2563eb",
            command=controller.open_keybind_menu,
            **btn_opts,
        ).pack(pady=(8, 3))

        tk.Button(
            hero,
            text="💰  RESET BANKROLL ($1,000)",
            bg="#052e16",
            fg=MUTED_TEXT,
            activebackground="#14532d",
            font=("Helvetica", 10, "bold"),
            width=32,
            pady=6,
            bd=1,
            cursor="hand2",
            command=controller.prompt_bankroll_reset,
        ).pack(pady=(6, 0))


# ==============================================================================
# BLACKJACK TABLE VIEW
# ==============================================================================
class BlackjackFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=BG_DARK)
        self.controller = controller
        self.engine = BlackjackEngine(num_decks=4)
        self._build_ui()
        self.refresh_ui("Place a bet and click 'DEAL' to start.")

    def _build_ui(self):
        top_bar = tk.Frame(self, bg="#052e16", padx=14, pady=8)
        top_bar.pack(fill="x")

        tk.Button(
            top_bar,
            text="← Main Menu",
            bg="#14532d",
            fg=CREAM,
            font=("Helvetica", 10, "bold"),
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=lambda: self.controller.show_frame("menu"),
        ).pack(side="left")

        self.status_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.status_var,
            bg="#052e16",
            fg=GOLD,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left", padx=18)

        self.bankroll_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.bankroll_var,
            bg="#052e16",
            fg="#fde047",
            font=("Helvetica", 12, "bold"),
        ).pack(side="right")

        self.canvas = tk.Canvas(
            self,
            bg=FELT_GREEN,
            highlightthickness=3,
            highlightbackground=GOLD_DIM,
            height=390,
        )
        self.canvas.pack(fill="both", expand=True, padx=16, pady=(12, 8))
        self.canvas.bind("<Configure>", lambda _e: self._redraw_table())

        ctrl_bar = tk.Frame(self, bg=BG_DARK, padx=16, pady=8)
        ctrl_bar.pack(fill="x")

        tk.Label(
            ctrl_bar,
            text="Bet ($):",
            bg=BG_DARK,
            fg=CREAM,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left")

        self.bet_entry = tk.Entry(ctrl_bar, width=8, font=("Helvetica", 11, "bold"), justify="center")
        self.bet_entry.insert(0, "50")
        self.bet_entry.pack(side="left", padx=(6, 14))

        self.deal_btn = tk.Button(
            ctrl_bar,
            text="DEAL",
            bg=GOLD,
            fg="#111827",
            font=("Helvetica", 10, "bold"),
            padx=16,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_deal,
        )
        self.deal_btn.pack(side="left", padx=4)

        self.hit_btn = tk.Button(
            ctrl_bar,
            text="HIT",
            bg="#15803d",
            fg="#ffffff",
            disabledforeground="#86efac",
            font=("Helvetica", 10, "bold"),
            padx=16,
            pady=6,
            bd=0,
            state="disabled",
            cursor="hand2",
            command=self.on_hit,
        )
        self.hit_btn.pack(side="left", padx=4)

        self.stand_btn = tk.Button(
            ctrl_bar,
            text="STAND",
            bg="#b91c1c",
            fg="#ffffff",
            disabledforeground="#fca5a5",
            font=("Helvetica", 10, "bold"),
            padx=16,
            pady=6,
            bd=0,
            state="disabled",
            cursor="hand2",
            command=self.on_stand,
        )
        self.stand_btn.pack(side="left", padx=4)

        tk.Button(
            ctrl_bar,
            text="Reset $1,000",
            bg="#052e16",
            fg=MUTED_TEXT,
            font=("Helvetica", 9, "bold"),
            padx=10,
            pady=6,
            bd=1,
            cursor="hand2",
            command=self.controller.prompt_bankroll_reset,
        ).pack(side="right")

    def handle_hotkey(self, action: str):
        if action == "deal" and str(self.deal_btn["state"]) != "disabled":
            self.on_deal()
        elif action == "hit" and str(self.hit_btn["state"]) != "disabled":
            self.on_hit()
        elif action == "stand" and str(self.stand_btn["state"]) != "disabled":
            self.on_stand()
        elif action == "raise_bet":
            adjust_entry_bet(self.bet_entry, self.controller.bet_step, self.controller.bankroll)
        elif action == "lower_bet":
            adjust_entry_bet(self.bet_entry, -self.controller.bet_step, self.controller.bankroll)

    def on_deal(self):
        try:
            bet = int(self.bet_entry.get().strip())
            msg, new_bankroll = self.engine.start_round(bet, self.controller.bankroll)
        except ValueError as exc:
            messagebox.showwarning("Invalid Bet", str(exc))
            return

        self.controller.set_bankroll(new_bankroll)
        self.deal_btn.config(state="disabled")
        active = not self.engine.round_over
        self.hit_btn.config(state="normal" if active else "disabled")
        self.stand_btn.config(state="normal" if active else "disabled")
        self.refresh_ui(msg)

    def on_hit(self):
        msg, new_bankroll = self.engine.hit(self.controller.bankroll)
        self.controller.set_bankroll(new_bankroll)
        if self.engine.round_over:
            self._end_round()
        self.refresh_ui(msg)

    def on_stand(self):
        msg, new_bankroll = self.engine.stand(self.controller.bankroll)
        self.controller.set_bankroll(new_bankroll)
        self._end_round()
        self.refresh_ui(msg)

    def _end_round(self):
        self.hit_btn.config(state="disabled")
        self.stand_btn.config(state="disabled")
        self.deal_btn.config(state="normal" if self.controller.bankroll > 0 else "disabled")

    def refresh_ui(self, status_msg: str | None = None):
        if status_msg is not None:
            self.status_var.set(status_msg)
        self.bankroll_var.set(f"Bankroll: ${self.controller.bankroll:,}")
        if self.engine.round_over:
            self.hit_btn.config(state="disabled")
            self.stand_btn.config(state="disabled")
            self.deal_btn.config(state="normal" if self.controller.bankroll > 0 else "disabled")
        self._redraw_table()

    def _redraw_table(self):
        self.canvas.delete("all")
        cw = max(self.canvas.winfo_width(), 720)
        ch = max(self.canvas.winfo_height(), 360)

        pad = 24
        self.canvas.create_arc(
            pad, -ch * 0.45, cw - pad, ch * 1.15,
            start=195, extent=150, style="arc", outline=GOLD_DIM, width=2,
        )
        self.canvas.create_text(
            cw // 2, ch * 0.48,
            text="BLACKJACK PAYS 3 TO 2  •  DEALER STANDS ON ALL 17s",
            fill="#86efac",
            font=("Georgia", 10, "bold"),
        )

        d_cards = self.engine.dealer_hand
        if not d_cards:
            d_label = "DEALER"
        elif self.engine.hide_dealer_hole_card and len(d_cards) >= 2:
            d_label = f"DEALER  (Showing: {self.engine.hand_value([d_cards[0]])})"
        else:
            d_label = f"DEALER  (Total: {self.engine.hand_value(d_cards)})"

        self.canvas.create_text(cw // 2, 26, text=d_label, fill=CREAM, font=("Helvetica", 12, "bold"))

        if d_cards:
            total_w = len(d_cards) * 88 - 12
            start_x = (cw - total_w) // 2
            for idx, c in enumerate(d_cards):
                is_hole = self.engine.hide_dealer_hole_card and idx == 1
                draw_playing_card(self.canvas, start_x + idx * 88, 44, c, face_down=is_hole)

        p_cards = self.engine.player_hand
        p_label = f"PLAYER  (Bet: ${self.engine.current_bet:,})"
        if p_cards:
            p_label += f"  •  Total: {self.engine.hand_value(p_cards)}"
        self.canvas.create_text(cw // 2, ch - 142, text=p_label, fill="#fde047", font=("Helvetica", 12, "bold"))

        if p_cards:
            total_w = len(p_cards) * 88 - 12
            start_x = (cw - total_w) // 2
            for idx, c in enumerate(p_cards):
                draw_playing_card(self.canvas, start_x + idx * 88, ch - 124, c, face_down=False)


# ==============================================================================
# TEXAS HOLD'EM (2-CARD HOLE POKER) TABLE VIEW
# ==============================================================================
class TexasHoldemFrame(tk.Frame):
    """Heads-up Texas Hold'em: 2 hole cards + 5 community cards (Flop, Turn, River)."""

    def __init__(self, parent, controller):
        super().__init__(parent, bg=BG_DARK)
        self.controller = controller
        self.deck: list[str] = []
        self.player_hole: list[str] = []
        self.dealer_hole: list[str] = []
        self.community: list[str] = []
        self.pot = 0
        self.dealer_bet = 0
        self.player_bet_street = 0
        self.phase = "idle"
        self._build_ui()
        self._sync_buttons()
        self.refresh_ui("Enter a blind/bet amount and click 'DEAL HAND' for Texas Hold'em.")

    def _build_ui(self):
        top_bar = tk.Frame(self, bg="#052e16", padx=14, pady=8)
        top_bar.pack(fill="x")

        tk.Button(
            top_bar,
            text="← Main Menu",
            bg="#14532d",
            fg=CREAM,
            font=("Helvetica", 10, "bold"),
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=lambda: self.controller.show_frame("menu"),
        ).pack(side="left")

        self.status_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.status_var,
            bg="#052e16",
            fg=GOLD,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left", padx=18)

        self.bankroll_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.bankroll_var,
            bg="#052e16",
            fg="#fde047",
            font=("Helvetica", 12, "bold"),
        ).pack(side="right")

        self.canvas = tk.Canvas(
            self,
            bg=FELT_GREEN,
            highlightthickness=3,
            highlightbackground=GOLD_DIM,
            height=390,
        )
        self.canvas.pack(fill="both", expand=True, padx=16, pady=(12, 8))
        self.canvas.bind("<Configure>", lambda _e: self._redraw_table())

        ctrl_bar = tk.Frame(self, bg=BG_DARK, padx=16, pady=8)
        ctrl_bar.pack(fill="x")

        tk.Label(
            ctrl_bar,
            text="Bet ($):",
            bg=BG_DARK,
            fg=CREAM,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left")

        self.bet_entry = tk.Entry(ctrl_bar, width=7, font=("Helvetica", 11, "bold"), justify="center")
        self.bet_entry.insert(0, "25")
        self.bet_entry.pack(side="left", padx=(6, 12))

        self.deal_btn = tk.Button(
            ctrl_bar,
            text="DEAL HAND",
            bg=GOLD,
            fg="#111827",
            font=("Helvetica", 10, "bold"),
            padx=14,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_deal_hand,
        )
        self.deal_btn.pack(side="left", padx=4)

        self.check_call_btn = tk.Button(
            ctrl_bar,
            text="CHECK / CALL",
            bg="#15803d",
            fg="#ffffff",
            disabledforeground="#86efac",
            font=("Helvetica", 10, "bold"),
            padx=14,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_check_or_call,
        )
        self.check_call_btn.pack(side="left", padx=4)

        self.bet_raise_btn = tk.Button(
            ctrl_bar,
            text="BET / RAISE",
            bg="#0f766e",
            fg="#ffffff",
            disabledforeground="#99f6e4",
            font=("Helvetica", 10, "bold"),
            padx=14,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_bet_or_raise,
        )
        self.bet_raise_btn.pack(side="left", padx=4)

        self.fold_btn = tk.Button(
            ctrl_bar,
            text="FOLD",
            bg="#b91c1c",
            fg="#ffffff",
            disabledforeground="#fca5a5",
            font=("Helvetica", 10, "bold"),
            padx=14,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_fold,
        )
        self.fold_btn.pack(side="left", padx=4)

    def handle_hotkey(self, action: str):
        if action == "deal" and str(self.deal_btn["state"]) != "disabled":
            self.on_deal_hand()
        elif action == "check_call" and str(self.check_call_btn["state"]) != "disabled":
            self.on_check_or_call()
        elif action == "bet_raise" and str(self.bet_raise_btn["state"]) != "disabled":
            self.on_bet_or_raise()
        elif action == "fold" and str(self.fold_btn["state"]) != "disabled":
            self.on_fold()
        elif action == "raise_bet":
            adjust_entry_bet(self.bet_entry, self.controller.bet_step, self.controller.bankroll)
        elif action == "lower_bet":
            adjust_entry_bet(self.bet_entry, -self.controller.bet_step, self.controller.bankroll)

    def _draw_card(self) -> str:
        if not self.deck:
            self.deck = make_shuffled_deck(1)
        return self.deck.pop(0)

    def _parse_bet(self) -> int:
        try:
            amt = int(self.bet_entry.get().strip())
        except ValueError:
            raise ValueError("Enter a valid integer bet.")
        if amt <= 0:
            raise ValueError("Bet must be greater than $0.")
        return amt

    def _to_call(self) -> int:
        return max(0, self.dealer_bet - self.player_bet_street)

    def on_deal_hand(self):
        try:
            blind = self._parse_bet()
        except ValueError as exc:
            messagebox.showwarning("Invalid Bet", str(exc))
            return

        if blind > self.controller.bankroll:
            messagebox.showwarning("Insufficient Bankroll", f"You only have ${self.controller.bankroll:,}.")
            return

        self.controller.set_bankroll(self.controller.bankroll - blind)
        self.deck = make_shuffled_deck(1)
        self.player_hole = [self._draw_card(), self._draw_card()]
        self.dealer_hole = [self._draw_card(), self._draw_card()]
        self.community = []
        self.pot = blind * 2
        self.dealer_bet = blind
        self.player_bet_street = blind
        self.phase = "preflop"

        self._sync_buttons()
        self.refresh_ui(f"Pre-Flop: Posted ${blind:,}. Hole: {self.player_hole[0]} {self.player_hole[1]}. Call, Raise, or Fold.")

    def _advance_street(self, action_note: str):
        self.dealer_bet = 0
        self.player_bet_street = 0

        if self.phase == "preflop":
            self.community = [self._draw_card(), self._draw_card(), self._draw_card()]
            self.phase = "flop"
            self._sync_buttons()
            self.refresh_ui(f"{action_note} Flop dealt! Check, Bet, or Fold.")
        elif self.phase == "flop":
            self.community.append(self._draw_card())
            self.phase = "turn"
            self._sync_buttons()
            self.refresh_ui(f"{action_note} Turn dealt! Check, Bet, or Fold.")
        elif self.phase == "turn":
            self.community.append(self._draw_card())
            self.phase = "river"
            self._sync_buttons()
            self.refresh_ui(f"{action_note} River dealt! Final betting round.")
        elif self.phase == "river":
            self._showdown(action_note)

    def on_check_or_call(self):
        if self.phase not in ("preflop", "flop", "turn", "river"):
            return

        to_call = self._to_call()
        if to_call > 0:
            if to_call > self.controller.bankroll:
                messagebox.showwarning("Insufficient Bankroll", f"Need ${to_call:,} to call.")
                return
            self.controller.set_bankroll(self.controller.bankroll - to_call)
            self.pot += to_call
            self.player_bet_street += to_call
            note = f"Called ${to_call:,}."
        else:
            note = "Checked."

        self._advance_street(note)

    def on_bet_or_raise(self):
        if self.phase not in ("preflop", "flop", "turn", "river"):
            return

        try:
            raise_amt = self._parse_bet()
        except ValueError as exc:
            messagebox.showwarning("Invalid Bet", str(exc))
            return

        to_call = self._to_call()
        total_needed = to_call + raise_amt
        if total_needed > self.controller.bankroll:
            messagebox.showwarning("Insufficient Bankroll", f"Need ${total_needed:,} to call and bet/raise.")
            return

        self.controller.set_bankroll(self.controller.bankroll - total_needed)
        self.pot += total_needed
        self.player_bet_street += total_needed

        if len(self.community) >= 3:
            d_score, _, _ = evaluate_best_seven_card_hand(self.dealer_hole + self.community)
            dealer_calls = (d_score[0] >= 1) or (random.random() < 0.65)
        else:
            dealer_calls = random.random() < 0.75

        if not dealer_calls:
            won = self.pot
            self.controller.set_bankroll(self.controller.bankroll + won)
            self.pot = 0
            self.phase = "showdown"
            self._sync_buttons()
            self.refresh_ui(f"Bet/Raise ${raise_amt:,} — Dealer folds! You win ${won:,}.")
            return

        self.dealer_bet = self.player_bet_street
        self.pot += raise_amt
        self._advance_street(f"Bet/Raise ${raise_amt:,} (dealer called).")

    def on_fold(self):
        if self.phase not in ("preflop", "flop", "turn", "river"):
            return
        lost = self.pot
        self.pot = 0
        self.phase = "showdown"
        self._sync_buttons()
        self.refresh_ui(f"You folded (${lost:,} pot to dealer). Click 'DEAL HAND' for a new hand.")

    def _showdown(self, prefix_msg: str):
        while len(self.community) < 5:
            self.community.append(self._draw_card())

        self.phase = "showdown"
        p_score, p_label, _ = evaluate_best_seven_card_hand(self.player_hole + self.community)
        d_score, d_label, _ = evaluate_best_seven_card_hand(self.dealer_hole + self.community)

        if p_score > d_score:
            payout = self.pot
            self.controller.set_bankroll(self.controller.bankroll + payout)
            outcome = f"You win ${payout:,} with {p_label} vs {d_label}!"
        elif d_score > p_score:
            outcome = f"Dealer wins ${self.pot:,} with {d_label} vs {p_label}."
        else:
            self.controller.set_bankroll(self.controller.bankroll + self.pot)
            outcome = f"Split pot ({p_label})! ${self.pot:,} returned."

        self.pot = 0
        self._sync_buttons()
        self.refresh_ui(f"{prefix_msg} {outcome}")

    def _sync_buttons(self):
        can_deal = (self.phase in ("idle", "showdown")) and self.controller.bankroll > 0
        is_betting = self.phase in ("preflop", "flop", "turn", "river")

        self.deal_btn.config(state="normal" if can_deal else "disabled")
        self.check_call_btn.config(state="normal" if is_betting else "disabled")
        self.bet_raise_btn.config(state="normal" if is_betting else "disabled")
        self.fold_btn.config(state="normal" if is_betting else "disabled")

        if is_betting:
            to_call = self._to_call()
            self.check_call_btn.config(text=f"CALL ${to_call}" if to_call > 0 else "CHECK")
            self.bet_raise_btn.config(text="RAISE" if to_call > 0 else "BET")
        else:
            self.check_call_btn.config(text="CHECK / CALL")
            self.bet_raise_btn.config(text="BET / RAISE")

    def refresh_ui(self, status_msg: str | None = None):
        if status_msg is not None:
            self.status_var.set(status_msg)
        self.bankroll_var.set(f"Bankroll: ${self.controller.bankroll:,}")
        self._sync_buttons()
        self._redraw_table()

    def _redraw_table(self):
        self.canvas.delete("all")
        cw = max(self.canvas.winfo_width(), 720)
        ch = max(self.canvas.winfo_height(), 360)

        pad = 24
        self.canvas.create_oval(pad + 30, 32, cw - pad - 30, ch - 32, outline=GOLD_DIM, width=2)

        reveal_dealer = (self.phase == "showdown" and len(self.dealer_hole) == 2)
        if not self.dealer_hole:
            d_title = "DEALER HOLE CARDS"
        elif reveal_dealer and len(self.community) == 5:
            _, d_hand, _ = evaluate_best_seven_card_hand(self.dealer_hole + self.community)
            d_title = f"DEALER  ({d_hand})"
        else:
            d_title = "DEALER HOLE CARDS  (Hidden)"

        self.canvas.create_text(cw // 2, 22, text=d_title, fill=CREAM, font=("Helvetica", 11, "bold"))
        if self.dealer_hole:
            total_dw = 2 * 88 - 12
            dsx = (cw - total_dw) // 2
            for idx, c in enumerate(self.dealer_hole):
                draw_playing_card(self.canvas, dsx + idx * 88, 38, c, face_down=not reveal_dealer)

        stage_name = self.phase.upper() if self.phase != "idle" else "WAITING"
        self.canvas.create_text(
            cw // 2, ch // 2 - 66,
            text=f"COMMUNITY BOARD  [{stage_name}]  •  POT: ${self.pot:,}",
            fill="#fde047",
            font=("Helvetica", 11, "bold"),
        )
        comm_w = 5 * 86 - 10
        csx = (cw - comm_w) // 2
        for i in range(5):
            if i < len(self.community):
                draw_playing_card(self.canvas, csx + i * 86, ch // 2 - 48, self.community[i], face_down=False)
            else:
                self.canvas.create_rectangle(
                    csx + i * 86, ch // 2 - 48,
                    csx + i * 86 + 76, ch // 2 - 48 + 108,
                    outline="#86efac", dash=(4, 3), width=1,
                )

        if self.player_hole:
            if len(self.community) >= 3:
                _, p_hand, _ = evaluate_best_seven_card_hand(self.player_hole + self.community)
                p_title = f"YOUR HOLE CARDS  ({p_hand})"
            else:
                p_title = "YOUR HOLE CARDS"
        else:
            p_title = "YOUR HOLE CARDS"

        self.canvas.create_text(cw // 2, ch - 138, text=p_title, fill="#fde047", font=("Helvetica", 11, "bold"))
        if self.player_hole:
            total_pw = 2 * 88 - 12
            psx = (cw - total_pw) // 2
            for idx, c in enumerate(self.player_hole):
                draw_playing_card(self.canvas, psx + idx * 88, ch - 120, c, face_down=False)


# ==============================================================================
# FIVE-CARD DRAW POKER TABLE VIEW
# ==============================================================================
class PokerFrame(tk.Frame):
    """Five-Card Draw Poker against a casino dealer with Hold/Draw and betting."""

    def __init__(self, parent, controller):
        super().__init__(parent, bg=BG_DARK)
        self.controller = controller
        self.deck: list[str] = []
        self.player_hand: list[str] = []
        self.dealer_hand: list[str] = []
        self.held: list[bool] = [False] * 5
        self.pot = 0
        self.current_bet = 20
        self.dealer_bet = 0
        self.player_bet_this_round = 0
        self.phase = "idle"
        self._card_rects: list[tuple[int, int, int, int]] = []

        self._build_ui()
        self._sync_buttons()
        self.refresh_ui("Set your ante/bet and click 'NEW HAND' to play Five-Card Draw.")

    def _build_ui(self):
        top_bar = tk.Frame(self, bg="#052e16", padx=14, pady=8)
        top_bar.pack(fill="x")

        tk.Button(
            top_bar,
            text="← Main Menu",
            bg="#14532d",
            fg=CREAM,
            font=("Helvetica", 10, "bold"),
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=lambda: self.controller.show_frame("menu"),
        ).pack(side="left")

        self.status_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.status_var,
            bg="#052e16",
            fg=GOLD,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left", padx=18)

        self.bankroll_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.bankroll_var,
            bg="#052e16",
            fg="#fde047",
            font=("Helvetica", 12, "bold"),
        ).pack(side="right")

        self.canvas = tk.Canvas(
            self,
            bg=FELT_GREEN,
            highlightthickness=3,
            highlightbackground=GOLD_DIM,
            height=385,
        )
        self.canvas.pack(fill="both", expand=True, padx=16, pady=(12, 8))
        self.canvas.bind("<Configure>", lambda _e: self._redraw_table())
        self.canvas.bind("<Button-1>", self.on_canvas_click)

        ctrl_bar = tk.Frame(self, bg=BG_DARK, padx=16, pady=8)
        ctrl_bar.pack(fill="x")

        tk.Label(
            ctrl_bar,
            text="Wager ($):",
            bg=BG_DARK,
            fg=CREAM,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left")

        self.bet_entry = tk.Entry(ctrl_bar, width=7, font=("Helvetica", 11, "bold"), justify="center")
        self.bet_entry.insert(0, "20")
        self.bet_entry.pack(side="left", padx=(6, 12))

        self.deal_btn = tk.Button(
            ctrl_bar,
            text="NEW HAND",
            bg=GOLD,
            fg="#111827",
            font=("Helvetica", 10, "bold"),
            padx=12,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_new_hand,
        )
        self.deal_btn.pack(side="left", padx=3)

        self.check_call_btn = tk.Button(
            ctrl_bar,
            text="CHECK / CALL",
            bg="#15803d",
            fg="#ffffff",
            disabledforeground="#86efac",
            font=("Helvetica", 10, "bold"),
            padx=12,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_check_or_call,
        )
        self.check_call_btn.pack(side="left", padx=3)

        self.bet_raise_btn = tk.Button(
            ctrl_bar,
            text="BET / RAISE",
            bg="#1d4ed8",
            fg="#ffffff",
            disabledforeground="#93c5fd",
            font=("Helvetica", 10, "bold"),
            padx=12,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_bet_or_raise,
        )
        self.bet_raise_btn.pack(side="left", padx=3)

        self.draw_btn = tk.Button(
            ctrl_bar,
            text="DRAW CARDS",
            bg="#d97706",
            fg="#ffffff",
            disabledforeground="#fde68a",
            font=("Helvetica", 10, "bold"),
            padx=12,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_draw_cards,
        )
        self.draw_btn.pack(side="left", padx=3)

        self.fold_btn = tk.Button(
            ctrl_bar,
            text="FOLD",
            bg="#b91c1c",
            fg="#ffffff",
            disabledforeground="#fca5a5",
            font=("Helvetica", 10, "bold"),
            padx=12,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_fold,
        )
        self.fold_btn.pack(side="left", padx=3)

    def handle_hotkey(self, action: str):
        if action == "deal" and str(self.deal_btn["state"]) != "disabled":
            self.on_new_hand()
        elif action == "check_call" and str(self.check_call_btn["state"]) != "disabled":
            self.on_check_or_call()
        elif action == "bet_raise" and str(self.bet_raise_btn["state"]) != "disabled":
            self.on_bet_or_raise()
        elif action == "draw" and str(self.draw_btn["state"]) != "disabled":
            self.on_draw_cards()
        elif action == "fold" and str(self.fold_btn["state"]) != "disabled":
            self.on_fold()
        elif action == "raise_bet":
            adjust_entry_bet(self.bet_entry, self.controller.bet_step, self.controller.bankroll)
        elif action == "lower_bet":
            adjust_entry_bet(self.bet_entry, -self.controller.bet_step, self.controller.bankroll)

    def _draw_from_deck(self) -> str:
        if not self.deck:
            self.deck = make_shuffled_deck(1)
        return self.deck.pop(0)

    def _parse_wager(self) -> int:
        try:
            amt = int(self.bet_entry.get().strip())
        except ValueError:
            raise ValueError("Enter a valid integer wager.")
        if amt <= 0:
            raise ValueError("Wager must be greater than $0.")
        return amt

    def on_new_hand(self):
        try:
            ante = self._parse_wager()
        except ValueError as exc:
            messagebox.showwarning("Invalid Wager", str(exc))
            return

        if ante > self.controller.bankroll:
            messagebox.showwarning("Insufficient Bankroll", f"You only have ${self.controller.bankroll:,}.")
            return

        self.controller.set_bankroll(self.controller.bankroll - ante)
        self.deck = make_shuffled_deck(1)
        self.player_hand = [self._draw_from_deck() for _ in range(5)]
        self.dealer_hand = [self._draw_from_deck() for _ in range(5)]
        self.held = [False] * 5
        self.pot = ante * 2
        self.current_bet = ante
        self.dealer_bet = ante
        self.player_bet_this_round = ante
        self.phase = "bet1"

        _, hand_name = evaluate_five_card_hand(self.player_hand)
        self._sync_buttons()
        self.refresh_ui(f"Dealt ({hand_name}). Check/Call, Bet/Raise, or Fold.")

    def _to_call(self) -> int:
        return max(0, self.dealer_bet - self.player_bet_this_round)

    def on_check_or_call(self):
        if self.phase not in ("bet1", "bet2"):
            return

        to_call = self._to_call()
        if to_call > 0:
            if to_call > self.controller.bankroll:
                messagebox.showwarning("Insufficient Bankroll", f"Need ${to_call:,} to call.")
                return
            self.controller.set_bankroll(self.controller.bankroll - to_call)
            self.pot += to_call
            self.player_bet_this_round += to_call
            action_desc = f"Called ${to_call:,}."
        else:
            action_desc = "Checked."

        if self.phase == "bet1":
            self.phase = "draw"
            self._sync_buttons()
            self.refresh_ui(f"{action_desc} Click cards to HOLD, then press DRAW CARDS.")
        else:
            self._resolve_showdown(action_desc)

    def on_bet_or_raise(self):
        if self.phase not in ("bet1", "bet2"):
            return

        try:
            raise_amt = self._parse_wager()
        except ValueError as exc:
            messagebox.showwarning("Invalid Wager", str(exc))
            return

        to_call = self._to_call()
        total_needed = to_call + raise_amt
        if total_needed > self.controller.bankroll:
            messagebox.showwarning("Insufficient Bankroll", f"Need ${total_needed:,} to call and raise.")
            return

        self.controller.set_bankroll(self.controller.bankroll - total_needed)
        self.pot += total_needed
        self.player_bet_this_round += total_needed
        self.current_bet = raise_amt

        d_rank_tuple, _ = evaluate_five_card_hand(self.dealer_hand)
        dealer_calls = (d_rank_tuple[0] >= 1) or (random.random() < 0.65)
        if not dealer_calls:
            won_pot = self.pot
            self.controller.set_bankroll(self.controller.bankroll + won_pot)
            self.pot = 0
            self.phase = "showdown"
            self._sync_buttons()
            self.refresh_ui(f"You raised ${raise_amt:,} — Dealer folds! You win pot of ${won_pot:,}.")
            return

        self.dealer_bet = self.player_bet_this_round
        self.pot += raise_amt

        if self.phase == "bet1":
            self.phase = "draw"
            self._sync_buttons()
            self.refresh_ui(f"Raised ${raise_amt:,}; dealer called. Click cards to HOLD, then DRAW CARDS.")
        else:
            self._resolve_showdown(f"Raised ${raise_amt:,}; dealer called.")

    def on_draw_cards(self):
        if self.phase != "draw":
            return

        replaced = 0
        for i in range(5):
            if not self.held[i]:
                self.player_hand[i] = self._draw_from_deck()
                replaced += 1

        d_replaced = self._dealer_draw()

        self.phase = "bet2"
        self.dealer_bet = self.player_bet_this_round
        _, p_hand_name = evaluate_five_card_hand(self.player_hand)
        self._sync_buttons()
        self.refresh_ui(
            f"Drew {replaced} card(s) (dealer drew {d_replaced}) — {p_hand_name}. Final betting round!"
        )

    def _dealer_draw(self) -> int:
        rank_tuple, _ = evaluate_five_card_hand(self.dealer_hand)
        cat = rank_tuple[0]
        if cat >= 4:
            return 0

        val_counts = {}
        for c in self.dealer_hand:
            v = RANK_VALUE[c[:-1]]
            val_counts[v] = val_counts.get(v, 0) + 1

        keep_vals = {v for v, cnt in val_counts.items() if cnt >= 2}
        if not keep_vals:
            sorted_vals = sorted((RANK_VALUE[c[:-1]] for c in self.dealer_hand), reverse=True)
            keep_vals = set(sorted_vals[:2])

        replaced = 0
        for idx, c in enumerate(self.dealer_hand):
            if RANK_VALUE[c[:-1]] not in keep_vals:
                self.dealer_hand[idx] = self._draw_from_deck()
                replaced += 1
        return replaced

    def on_fold(self):
        if self.phase not in ("bet1", "bet2", "draw"):
            return
        lost_pot = self.pot
        self.pot = 0
        self.phase = "showdown"
        self._sync_buttons()
        self.refresh_ui(f"You folded (${lost_pot:,} pot to dealer). Click 'NEW HAND' to play again.")

    def _resolve_showdown(self, prefix_msg: str):
        self.phase = "showdown"
        p_score, p_label = evaluate_five_card_hand(self.player_hand)
        d_score, d_label = evaluate_five_card_hand(self.dealer_hand)

        if p_score > d_score:
            payout = self.pot
            self.controller.set_bankroll(self.controller.bankroll + payout)
            outcome = f"You win ${payout:,} with {p_label} vs {d_label}!"
        elif d_score > p_score:
            outcome = f"Dealer wins ${self.pot:,} with {d_label} vs {p_label}."
        else:
            self.controller.set_bankroll(self.controller.bankroll + self.pot)
            outcome = f"Split pot ({p_label})! ${self.pot:,} returned."

        self.pot = 0
        self._sync_buttons()
        self.refresh_ui(f"{prefix_msg} {outcome}")

    def on_canvas_click(self, event):
        if self.phase != "draw":
            return
        for idx, (x1, y1, x2, y2) in enumerate(self._card_rects):
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.held[idx] = not self.held[idx]
                self._redraw_table()
                return

    def _sync_buttons(self):
        can_new = (self.phase in ("idle", "showdown")) and self.controller.bankroll > 0
        is_betting = self.phase in ("bet1", "bet2")
        is_drawing = self.phase == "draw"

        self.deal_btn.config(state="normal" if can_new else "disabled")
        self.check_call_btn.config(state="normal" if is_betting else "disabled")
        self.bet_raise_btn.config(state="normal" if is_betting else "disabled")
        self.draw_btn.config(state="normal" if is_drawing else "disabled")
        self.fold_btn.config(state="normal" if (is_betting or is_drawing) else "disabled")

        if is_betting:
            to_call = self._to_call()
            self.check_call_btn.config(text=f"CALL ${to_call}" if to_call > 0 else "CHECK")
            self.bet_raise_btn.config(text="RAISE" if to_call > 0 else "BET")
        else:
            self.check_call_btn.config(text="CHECK / CALL")
            self.bet_raise_btn.config(text="BET / RAISE")

    def refresh_ui(self, status_msg: str | None = None):
        if status_msg is not None:
            self.status_var.set(status_msg)
        self.bankroll_var.set(f"Bankroll: ${self.controller.bankroll:,}")
        self._sync_buttons()
        self._redraw_table()

    def _redraw_table(self):
        self.canvas.delete("all")
        self._card_rects.clear()

        cw = max(self.canvas.winfo_width(), 720)
        ch = max(self.canvas.winfo_height(), 360)

        pad = 24
        self.canvas.create_arc(
            pad, -ch * 0.45, cw - pad, ch * 1.15,
            start=195, extent=150, style="arc", outline=GOLD_DIM, width=2,
        )

        self.canvas.create_rectangle(cw // 2 - 110, ch // 2 - 20, cw // 2 + 110, ch // 2 + 18, fill="#052e16", outline=GOLD, width=1.5)
        self.canvas.create_text(
            cw // 2, ch // 2 - 1,
            text=f"POT: ${self.pot:,}",
            fill="#fde047",
            font=("Helvetica", 12, "bold"),
        )

        reveal_dealer = (self.phase == "showdown" and len(self.dealer_hand) == 5)
        if not self.dealer_hand:
            d_text = "DEALER"
        elif reveal_dealer:
            _, d_hand_name = evaluate_five_card_hand(self.dealer_hand)
            d_text = f"DEALER  ({d_hand_name})"
        else:
            d_text = "DEALER  (5 Cards)"

        self.canvas.create_text(cw // 2, 24, text=d_text, fill=CREAM, font=("Helvetica", 12, "bold"))

        if self.dealer_hand:
            total_w = 5 * 88 - 12
            start_x = (cw - total_w) // 2
            for idx, c in enumerate(self.dealer_hand):
                draw_playing_card(self.canvas, start_x + idx * 88, 42, c, face_down=not reveal_dealer)

        if self.player_hand:
            _, p_hand_name = evaluate_five_card_hand(self.player_hand)
            p_text = f"YOUR HAND  ({p_hand_name})"
            if self.phase == "draw":
                p_text += "  —  Click cards to toggle HOLD"
        else:
            p_text = "YOUR HAND"

        self.canvas.create_text(cw // 2, ch - 154, text=p_text, fill="#fde047", font=("Helvetica", 11, "bold"))

        if self.player_hand:
            total_w = 5 * 88 - 12
            start_x = (cw - total_w) // 2
            card_y = ch - 134
            for idx, c in enumerate(self.player_hand):
                cx = start_x + idx * 88
                is_held = self.held[idx] and self.phase == "draw"
                draw_playing_card(self.canvas, cx, card_y, c, face_down=False, highlight=is_held)
                self._card_rects.append((cx, card_y, cx + 76, card_y + 108))

                if is_held:
                    self.canvas.create_text(
                        cx + 38, card_y + 120,
                        text="HELD",
                        fill="#fde047",
                        font=("Helvetica", 9, "bold"),
                    )


# ==============================================================================
# SLOT MACHINE VIEW (3-REEL & 5-REEL MODES)
# ==============================================================================
class SlotMachineFrame(tk.Frame):
    """Casino Slot Machine supporting both 3-reel and 5-reel play."""

    def __init__(self, parent, controller):
        super().__init__(parent, bg=BG_DARK)
        self.controller = controller
        self.num_reels = 3
        self.reels: list[str] = ["7", "★", "♦"]
        self.spinning = False
        self._build_ui()
        self._draw_reels()
        self.refresh_ui("Choose 3 or 5 reels, set your bet, and press SPIN.")

    def _build_ui(self):
        top_bar = tk.Frame(self, bg="#052e16", padx=14, pady=8)
        top_bar.pack(fill="x")

        tk.Button(
            top_bar,
            text="← Main Menu",
            bg="#14532d",
            fg=CREAM,
            font=("Helvetica", 10, "bold"),
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=lambda: self.controller.show_frame("menu"),
        ).pack(side="left")

        self.status_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.status_var,
            bg="#052e16",
            fg=GOLD,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left", padx=18)

        self.bankroll_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.bankroll_var,
            bg="#052e16",
            fg="#fde047",
            font=("Helvetica", 12, "bold"),
        ).pack(side="right")

        mode_bar = tk.Frame(self, bg=BG_DARK, padx=16, pady=8)
        mode_bar.pack(fill="x", pady=(8, 0))

        tk.Label(
            mode_bar,
            text="Reel Mode:",
            bg=BG_DARK,
            fg=CREAM,
            font=("Helvetica", 10, "bold"),
        ).pack(side="left", padx=(0, 8))

        self.mode_3_btn = tk.Button(
            mode_bar,
            text="3-REEL CLASSIC",
            bg=GOLD,
            fg="#111827",
            font=("Helvetica", 9, "bold"),
            padx=12,
            pady=4,
            bd=0,
            cursor="hand2",
            command=lambda: self.set_reel_mode(3),
        )
        self.mode_3_btn.pack(side="left", padx=3)

        self.mode_5_btn = tk.Button(
            mode_bar,
            text="5-REEL DELUXE",
            bg="#374151",
            fg=CREAM,
            font=("Helvetica", 9, "bold"),
            padx=12,
            pady=4,
            bd=0,
            cursor="hand2",
            command=lambda: self.set_reel_mode(5),
        )
        self.mode_5_btn.pack(side="left", padx=3)

        self.canvas = tk.Canvas(
            self,
            bg=FELT_GREEN,
            highlightthickness=3,
            highlightbackground=GOLD_DIM,
            height=360,
        )
        self.canvas.pack(fill="both", expand=True, padx=16, pady=(8, 8))
        self.canvas.bind("<Configure>", lambda _e: self._draw_reels())

        ctrl_bar = tk.Frame(self, bg=BG_DARK, padx=16, pady=8)
        ctrl_bar.pack(fill="x")

        tk.Label(
            ctrl_bar,
            text="Bet ($):",
            bg=BG_DARK,
            fg=CREAM,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left")

        self.bet_entry = tk.Entry(ctrl_bar, width=8, font=("Helvetica", 11, "bold"), justify="center")
        self.bet_entry.insert(0, "25")
        self.bet_entry.pack(side="left", padx=(6, 14))

        self.spin_btn = tk.Button(
            ctrl_bar,
            text="SPIN REELS",
            bg=GOLD,
            fg="#111827",
            disabledforeground="#a16207",
            font=("Helvetica", 11, "bold"),
            padx=20,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_spin,
        )
        self.spin_btn.pack(side="left", padx=4)

    def handle_hotkey(self, action: str):
        if action == "spin" and str(self.spin_btn["state"]) != "disabled":
            self.on_spin()
        elif action == "raise_bet":
            adjust_entry_bet(self.bet_entry, self.controller.bet_step, self.controller.bankroll)
        elif action == "lower_bet":
            adjust_entry_bet(self.bet_entry, -self.controller.bet_step, self.controller.bankroll)

    def set_reel_mode(self, reels_count: int):
        if self.spinning:
            return
        self.num_reels = reels_count
        self.reels = [random.choice([s for s, _, _ in SLOT_SYMBOLS]) for _ in range(self.num_reels)]

        if reels_count == 3:
            self.mode_3_btn.config(bg=GOLD, fg="#111827")
            self.mode_5_btn.config(bg="#374151", fg=CREAM)
        else:
            self.mode_5_btn.config(bg=GOLD, fg="#111827")
            self.mode_3_btn.config(bg="#374151", fg=CREAM)

        self._draw_reels()
        self.refresh_ui(f"Switched to {reels_count}-Reel Slot Machine.")

    def _random_symbol(self) -> str:
        symbols = [s for s, _, _ in SLOT_SYMBOLS]
        weights = [w for _, _, w in SLOT_SYMBOLS]
        return random.choices(symbols, weights=weights, k=1)[0]

    def _evaluate_reels(self, outcome: list[str]) -> tuple[int, str]:
        n = len(outcome)
        if len(set(outcome)) == 1:
            sym = outcome[0]
            if sym == "7":
                mult = 150 if n == 5 else 60
                return mult, f"MEGA JACKPOT ({sym * n})! {mult}x payout!"
            mult = 40 if n == 5 else 18
            return mult, f"{n}-of-a-Kind ({sym})! {mult}x payout!"

        lead_sym = outcome[0]
        lead_count = 1
        for s in outcome[1:]:
            if s == lead_sym:
                lead_count += 1
            else:
                break

        if lead_count >= 3:
            mult = {3: 5, 4: 15}[lead_count]
            return mult, f"{lead_count}x {lead_sym} in a row! {mult}x payout!"

        jackpot_syms = outcome.count("7") + outcome.count("★")
        if jackpot_syms >= 3 and n == 5:
            return 3, f"{jackpot_syms} 7/★ symbols! 3x payout!"

        return 0, "No winning line — try again!"

    def on_spin(self):
        if self.spinning:
            return

        try:
            bet = int(self.bet_entry.get().strip())
        except ValueError:
            messagebox.showwarning("Invalid Bet", "Enter a valid integer bet.")
            return

        if bet <= 0:
            messagebox.showwarning("Invalid Bet", "Bet must be greater than $0.")
            return
        if bet > self.controller.bankroll:
            messagebox.showwarning("Insufficient Bankroll", f"You only have ${self.controller.bankroll:,}.")
            return

        self.controller.set_bankroll(self.controller.bankroll - bet)
        self.spinning = True
        self.spin_btn.config(state="disabled")
        self.mode_3_btn.config(state="disabled")
        self.mode_5_btn.config(state="disabled")
        self.refresh_ui(f"Spinning {self.num_reels} reels...")

        final_reels = [self._random_symbol() for _ in range(self.num_reels)]
        self._animate_reels(step=0, total_steps=18, final_reels=final_reels, bet=bet)

    def _animate_reels(self, step: int, total_steps: int, final_reels: list[str], bet: int):
        current_view = []
        for idx in range(self.num_reels):
            stop_at = total_steps - (self.num_reels - 1 - idx) * 2
            if step >= stop_at:
                current_view.append(final_reels[idx])
            else:
                current_view.append(self._random_symbol())

        self.reels = current_view
        self._draw_reels()

        if step < total_steps:
            self.after(55, lambda: self._animate_reels(step + 1, total_steps, final_reels, bet))
        else:
            self._finish_spin(final_reels, bet)

    def _finish_spin(self, final_reels: list[str], bet: int):
        self.reels = final_reels
        mult, desc = self._evaluate_reels(final_reels)
        payout = bet * mult
        if payout > 0:
            self.controller.set_bankroll(self.controller.bankroll + payout)
            msg = f"{desc} Won ${payout:,}!"
        else:
            msg = f"{desc} Lost ${bet:,}."

        self.spinning = False
        self.mode_3_btn.config(state="normal")
        self.mode_5_btn.config(state="normal")
        self.spin_btn.config(state="normal" if self.controller.bankroll > 0 else "disabled")
        self.refresh_ui(msg)

    def refresh_ui(self, status_msg: str | None = None):
        if status_msg is not None:
            self.status_var.set(status_msg)
        self.bankroll_var.set(f"Bankroll: ${self.controller.bankroll:,}")
        if not self.spinning:
            self.mode_3_btn.config(state="normal")
            self.mode_5_btn.config(state="normal")
            self.spin_btn.config(state="normal" if self.controller.bankroll > 0 else "disabled")
        self._draw_reels()

    def _symbol_color(self, sym: str) -> str:
        for s, col, _ in SLOT_SYMBOLS:
            if s == sym:
                return col
        return CREAM

    def _draw_reels(self):
        self.canvas.delete("all")
        cw = max(self.canvas.winfo_width(), 720)
        ch = max(self.canvas.winfo_height(), 320)

        box_w = min(cw - 80, self.num_reels * 112 + 60)
        box_h = 170
        bx1 = (cw - box_w) // 2
        by1 = (ch - box_h) // 2 - 10
        bx2 = bx1 + box_w
        by2 = by1 + box_h

        self.canvas.create_rectangle(bx1, by1, bx2, by2, fill="#052e16", outline=GOLD, width=3)
        self.canvas.create_text(
            cw // 2, by1 - 18,
            text=f"ROYAL SLOTS  •  {self.num_reels}-REEL MODE",
            fill="#fde047",
            font=("Georgia", 12, "bold"),
        )

        self.canvas.create_text(bx1 - 14, (by1 + by2) // 2, text="▶", fill=GOLD, font=("Helvetica", 14, "bold"))
        self.canvas.create_text(bx2 + 14, (by1 + by2) // 2, text="◀", fill=GOLD, font=("Helvetica", 14, "bold"))

        reel_w = min(92, (box_w - 32 - (self.num_reels - 1) * 10) // self.num_reels)
        reel_h = 118
        total_rw = self.num_reels * reel_w + (self.num_reels - 1) * 10
        rx_start = (cw - total_rw) // 2
        ry1 = by1 + (box_h - reel_h) // 2
        ry2 = ry1 + reel_h

        for i in range(self.num_reels):
            rx1 = rx_start + i * (reel_w + 10)
            rx2 = rx1 + reel_w
            self.canvas.create_rectangle(rx1, ry1, rx2, ry2, fill="#111827", outline="#fde68a", width=2)

            sym = self.reels[i] if i < len(self.reels) else "7"
            col = self._symbol_color(sym)
            font_sz = 22 if sym == "BAR" else 34
            self.canvas.create_text(
                (rx1 + rx2) // 2, (ry1 + ry2) // 2,
                text=sym,
                fill=col,
                font=("Helvetica", font_sz, "bold"),
            )

        self.canvas.create_text(
            cw // 2, by2 + 22,
            text="All Matching: 7s up to 150x (5-Reel) / 60x (3-Reel)  •  3+ Consecutive Left Symbols Pay",
            fill=MUTED_TEXT,
            font=("Helvetica", 9, "bold"),
        )


# ==============================================================================
# COIN FLIP TABLE VIEW (HEADS OR TAILS • 2X PAYOUT)
# ==============================================================================
class CoinFlipFrame(tk.Frame):
    """Animated Heads-or-Tails Coin Flip game with 1:1 (2x) payout."""

    def __init__(self, parent, controller):
        super().__init__(parent, bg=BG_DARK)
        self.controller = controller
        self.flipping = False
        self.current_face = "HEADS"
        self.scale_y = 1.0
        self.streak = 0
        self.history: list[str] = []

        self._build_ui()
        self._draw_coin()
        self.refresh_ui("Choose HEADS or TAILS, set your bet, and flip for 2x payout!")

    def _build_ui(self):
        top_bar = tk.Frame(self, bg="#052e16", padx=14, pady=8)
        top_bar.pack(fill="x")

        tk.Button(
            top_bar,
            text="← Main Menu",
            bg="#14532d",
            fg=CREAM,
            font=("Helvetica", 10, "bold"),
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=lambda: self.controller.show_frame("menu"),
        ).pack(side="left")

        self.status_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.status_var,
            bg="#052e16",
            fg=GOLD,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left", padx=18)

        self.bankroll_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.bankroll_var,
            bg="#052e16",
            fg="#fde047",
            font=("Helvetica", 12, "bold"),
        ).pack(side="right")

        self.canvas = tk.Canvas(
            self,
            bg=FELT_GREEN,
            highlightthickness=3,
            highlightbackground=GOLD_DIM,
            height=390,
        )
        self.canvas.pack(fill="both", expand=True, padx=16, pady=(12, 8))
        self.canvas.bind("<Configure>", lambda _e: self._draw_coin())

        ctrl_bar = tk.Frame(self, bg=BG_DARK, padx=16, pady=8)
        ctrl_bar.pack(fill="x")

        tk.Label(
            ctrl_bar,
            text="Bet ($):",
            bg=BG_DARK,
            fg=CREAM,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left")

        self.bet_entry = tk.Entry(ctrl_bar, width=8, font=("Helvetica", 11, "bold"), justify="center")
        self.bet_entry.insert(0, "25")
        self.bet_entry.pack(side="left", padx=(6, 14))

        self.heads_btn = tk.Button(
            ctrl_bar,
            text="FLIP HEADS",
            bg=GOLD,
            fg="#111827",
            disabledforeground="#a16207",
            font=("Helvetica", 11, "bold"),
            padx=18,
            pady=6,
            bd=0,
            cursor="hand2",
            command=lambda: self.on_flip("HEADS"),
        )
        self.heads_btn.pack(side="left", padx=5)

        self.tails_btn = tk.Button(
            ctrl_bar,
            text="FLIP TAILS",
            bg="#0f766e",
            fg="#ffffff",
            disabledforeground="#99f6e4",
            font=("Helvetica", 11, "bold"),
            padx=18,
            pady=6,
            bd=0,
            cursor="hand2",
            command=lambda: self.on_flip("TAILS"),
        )
        self.tails_btn.pack(side="left", padx=5)

        tk.Button(
            ctrl_bar,
            text="Reset $1,000",
            bg="#052e16",
            fg=MUTED_TEXT,
            font=("Helvetica", 9, "bold"),
            padx=10,
            pady=6,
            bd=1,
            cursor="hand2",
            command=self.controller.prompt_bankroll_reset,
        ).pack(side="right")

    def handle_hotkey(self, action: str):
        if action == "flip_heads" and str(self.heads_btn["state"]) != "disabled":
            self.on_flip("HEADS")
        elif action == "flip_tails" and str(self.tails_btn["state"]) != "disabled":
            self.on_flip("TAILS")
        elif action == "raise_bet":
            adjust_entry_bet(self.bet_entry, self.controller.bet_step, self.controller.bankroll)
        elif action == "lower_bet":
            adjust_entry_bet(self.bet_entry, -self.controller.bet_step, self.controller.bankroll)

    def on_flip(self, chosen_side: str):
        if self.flipping:
            return

        try:
            bet = int(self.bet_entry.get().strip())
        except ValueError:
            messagebox.showwarning("Invalid Bet", "Enter a valid integer bet.")
            return

        if bet <= 0:
            messagebox.showwarning("Invalid Bet", "Bet must be greater than $0.")
            return
        if bet > self.controller.bankroll:
            messagebox.showwarning("Insufficient Bankroll", f"You only have ${self.controller.bankroll:,}.")
            return

        self.controller.set_bankroll(self.controller.bankroll - bet)
        self.flipping = True
        self.heads_btn.config(state="disabled")
        self.tails_btn.config(state="disabled")
        self.refresh_ui(f"Called {chosen_side} for ${bet:,} — Flipping coin...")

        result_side = random.choice(["HEADS", "TAILS"])
        self._animate_flip(step=0, total_steps=20, chosen_side=chosen_side, result_side=result_side, bet=bet)

    def _animate_flip(self, step: int, total_steps: int, chosen_side: str, result_side: str, bet: int):
        if step < total_steps:
            phase = (step / total_steps) * math.pi * 6
            self.scale_y = max(0.12, abs(math.cos(phase)))
            half_turns = int(phase / (math.pi / 2))
            self.current_face = "HEADS" if (half_turns % 2 == 0) else "TAILS"
            self._draw_coin()
            self.after(32, lambda: self._animate_flip(step + 1, total_steps, chosen_side, result_side, bet))
        else:
            self.scale_y = 1.0
            self.current_face = result_side
            self._finish_flip(chosen_side, result_side, bet)

    def _finish_flip(self, chosen_side: str, result_side: str, bet: int):
        self.history.insert(0, "H" if result_side == "HEADS" else "T")
        self.history = self.history[:14]

        if chosen_side == result_side:
            payout = bet * 2
            self.streak += 1
            self.controller.set_bankroll(self.controller.bankroll + payout)
            msg = f"{result_side}! You win +${bet:,} (Streak: {self.streak})!"
        else:
            self.streak = 0
            msg = f"{result_side}! You lose ${bet:,}."

        self.flipping = False
        self.refresh_ui(msg)

    def refresh_ui(self, status_msg: str | None = None):
        if status_msg is not None:
            self.status_var.set(status_msg)
        self.bankroll_var.set(f"Bankroll: ${self.controller.bankroll:,}")
        if not self.flipping:
            can_play = self.controller.bankroll > 0
            self.heads_btn.config(state="normal" if can_play else "disabled")
            self.tails_btn.config(state="normal" if can_play else "disabled")
        self._draw_coin()

    def _draw_coin(self):
        self.canvas.delete("all")
        cw = max(self.canvas.winfo_width(), 720)
        ch = max(self.canvas.winfo_height(), 360)

        pad = 24
        self.canvas.create_oval(pad + 60, 26, cw - pad - 60, ch - 26, outline=GOLD_DIM, width=2)

        self.canvas.create_text(
            cw // 2, 46,
            text="COIN FLIP  •  50/50 ODDS  •  PAYS 2X",
            fill="#86efac",
            font=("Georgia", 11, "bold"),
        )

        cx, cy = cw // 2, ch // 2 - 6
        rx = 82
        ry = max(12, int(82 * self.scale_y))

        is_heads = self.current_face == "HEADS"
        outer_fill = "#facc15" if is_heads else "#cbd5e1"
        inner_fill = "#ca8a04" if is_heads else "#64748b"
        text_color = "#111827" if is_heads else "#ffffff"

        # Drop shadow
        self.canvas.create_oval(cx - rx + 4, cy - ry + 8, cx + rx + 4, cy + ry + 8, fill="#052e16", outline="")
        # Coin rim
        self.canvas.create_oval(cx - rx, cy - ry, cx + rx, cy + ry, fill=outer_fill, outline="#fef08a", width=3)
        # Inner ring
        if ry > 22:
            self.canvas.create_oval(
                cx - rx + 12, cy - ry + 10,
                cx + rx - 12, cy + ry - 10,
                fill=inner_fill,
                outline="#fefce8",
                width=2,
            )
            font_sz = max(10, int(18 * self.scale_y))
            self.canvas.create_text(
                cx, cy,
                text=self.current_face,
                fill=text_color,
                font=("Georgia", font_sz, "bold"),
            )

        hist_str = "  ".join(self.history) if self.history else "None yet"
        self.canvas.create_text(
            cw // 2, ch - 46,
            text=f"Win Streak: {self.streak}   •   Recent Flips: {hist_str}",
            fill="#fde047",
            font=("Helvetica", 10, "bold"),
        )


# ==============================================================================
# EUROPEAN ROULETTE VIEW (REALISTIC BETTING TABLE + SPINNING WHEEL)
# ==============================================================================
class RouletteFrame(tk.Frame):
    CHIP_VALUES = [5, 25, 100, 500]
    CHIP_COLORS = {
        5: ("#dc2626", "#ffffff"),
        25: ("#16a34a", "#ffffff"),
        100: ("#18181b", "#facc15"),
        500: ("#7e22ce", "#ffffff"),
    }

    def __init__(self, parent, controller):
        super().__init__(parent, bg=BG_DARK)
        self.controller = controller
        self.selected_chip = 25
        self.bets: dict[tuple[str, object], int] = {}
        self.spinning = False
        self.wheel_angle = 0.0
        self.last_winning_num: int | None = None
        self.history: list[int] = []
        self._spot_rects: dict[tuple[str, object], tuple[int, int, int, int]] = {}

        self._build_ui()
        self._draw_wheel(0.0)
        self._draw_betting_table()
        self.refresh_ui("Select a chip, click squares on the felt, and press SPIN WHEEL.")

    def _build_ui(self):
        top_bar = tk.Frame(self, bg="#052e16", padx=14, pady=8)
        top_bar.pack(fill="x")

        tk.Button(
            top_bar,
            text="← Main Menu",
            bg="#14532d",
            fg=CREAM,
            font=("Helvetica", 10, "bold"),
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=lambda: self.controller.show_frame("menu"),
        ).pack(side="left")

        self.status_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.status_var,
            bg="#052e16",
            fg=GOLD,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left", padx=16)

        self.bankroll_var = tk.StringVar()
        tk.Label(
            top_bar,
            textvariable=self.bankroll_var,
            bg="#052e16",
            fg="#fde047",
            font=("Helvetica", 12, "bold"),
        ).pack(side="right")

        main_area = tk.Frame(self, bg=BG_DARK)
        main_area.pack(fill="both", expand=True, padx=14, pady=10)

        left_panel = tk.Frame(main_area, bg=FELT_GREEN, highlightbackground=GOLD_DIM, highlightthickness=2, padx=10, pady=10)
        left_panel.pack(side="left", fill="y", padx=(0, 12))

        tk.Label(
            left_panel,
            text="EUROPEAN WHEEL",
            bg=FELT_GREEN,
            fg=GOLD,
            font=("Georgia", 12, "bold"),
        ).pack()

        self.wheel_canvas = tk.Canvas(left_panel, width=250, height=250, bg=FELT_GREEN, highlightthickness=0)
        self.wheel_canvas.pack(pady=6)

        self.result_badge = tk.Label(
            left_panel,
            text="—",
            bg="#052e16",
            fg=CREAM,
            font=("Helvetica", 18, "bold"),
            width=6,
            pady=4,
        )
        self.result_badge.pack(pady=(2, 6))

        tk.Label(left_panel, text="Recent Numbers:", bg=FELT_GREEN, fg=MUTED_TEXT, font=("Helvetica", 9, "bold")).pack()
        self.history_label = tk.Label(left_panel, text="None yet", bg=FELT_GREEN, fg=CREAM, font=("Helvetica", 9), wraplength=230)
        self.history_label.pack()

        right_panel = tk.Frame(main_area, bg=FELT_GREEN, highlightbackground=GOLD_DIM, highlightthickness=2, padx=12, pady=10)
        right_panel.pack(side="left", fill="both", expand=True)

        tk.Label(
            right_panel,
            text="EUROPEAN ROULETTE TABLE  (Single Zero • 35:1 Straight Up)",
            bg=FELT_GREEN,
            fg=CREAM,
            font=("Georgia", 11, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        self.table_canvas = tk.Canvas(
            right_panel,
            bg=FELT_GREEN,
            highlightthickness=2,
            highlightbackground="#86efac",
            height=270,
        )
        self.table_canvas.pack(fill="both", expand=True)
        self.table_canvas.bind("<Configure>", lambda _e: self._draw_betting_table())
        self.table_canvas.bind("<Button-1>", self.on_table_click)

        bottom_bar = tk.Frame(self, bg=BG_DARK, padx=14, pady=8)
        bottom_bar.pack(fill="x")

        tk.Label(bottom_bar, text="Chips:", bg=BG_DARK, fg=CREAM, font=("Helvetica", 11, "bold")).pack(side="left", padx=(0, 8))

        self.chip_buttons = {}
        for val in self.CHIP_VALUES:
            bg_c, fg_c = self.CHIP_COLORS[val]
            btn = tk.Button(
                bottom_bar,
                text=f"${val}",
                bg=bg_c,
                fg=fg_c,
                font=("Helvetica", 10, "bold"),
                width=5,
                pady=5,
                relief="raised",
                bd=2,
                cursor="hand2",
                command=lambda v=val: self.select_chip(v),
            )
            btn.pack(side="left", padx=3)
            self.chip_buttons[val] = btn

        self.total_bet_var = tk.StringVar(value="Table Bet: $0")
        tk.Label(
            bottom_bar,
            textvariable=self.total_bet_var,
            bg=BG_DARK,
            fg="#fde047",
            font=("Helvetica", 11, "bold"),
        ).pack(side="left", padx=18)

        self.spin_btn = tk.Button(
            bottom_bar,
            text="SPIN WHEEL",
            bg=GOLD,
            fg="#111827",
            font=("Helvetica", 11, "bold"),
            padx=18,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_spin,
        )
        self.spin_btn.pack(side="right", padx=4)

        self.clear_btn = tk.Button(
            bottom_bar,
            text="Clear Bets",
            bg="#374151",
            fg=CREAM,
            font=("Helvetica", 10, "bold"),
            padx=12,
            pady=6,
            bd=0,
            cursor="hand2",
            command=self.on_clear_bets,
        )
        self.clear_btn.pack(side="right", padx=4)

    def handle_hotkey(self, action: str):
        if action == "spin" and str(self.spin_btn["state"]) != "disabled":
            self.on_spin()
        elif action == "clear_bets" and str(self.clear_btn["state"]) != "disabled":
            self.on_clear_bets()
        elif action == "raise_bet" and not self.spinning:
            idx = self.CHIP_VALUES.index(self.selected_chip)
            if idx + 1 < len(self.CHIP_VALUES):
                self.select_chip(self.CHIP_VALUES[idx + 1])
        elif action == "lower_bet" and not self.spinning:
            idx = self.CHIP_VALUES.index(self.selected_chip)
            if idx - 1 >= 0:
                self.select_chip(self.CHIP_VALUES[idx - 1])

    def select_chip(self, val: int):
        if self.spinning:
            return
        self.selected_chip = val
        for v, btn in self.chip_buttons.items():
            btn.config(relief="sunken" if v == val else "raised", bd=3 if v == val else 2)

    def total_table_bet(self) -> int:
        return sum(self.bets.values())

    def refresh_ui(self, status_msg: str | None = None):
        if status_msg is not None:
            self.status_var.set(status_msg)
        self.bankroll_var.set(f"Bankroll: ${self.controller.bankroll:,}")
        self.total_bet_var.set(f"Table Bet: ${self.total_table_bet():,}")
        if not self.spinning:
            self.clear_btn.config(state="normal")
            self.spin_btn.config(state="normal" if self.controller.bankroll > 0 else "disabled")
        self._draw_betting_table()

    def on_table_click(self, event):
        if self.spinning:
            return
        clicked_key = None
        for key, (x1, y1, x2, y2) in self._spot_rects.items():
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                clicked_key = key
                break

        if clicked_key is None:
            return

        available = self.controller.bankroll - self.total_table_bet()
        add_amt = min(self.selected_chip, available)
        if add_amt <= 0:
            messagebox.showwarning("Insufficient Bankroll", "Not enough bankroll to add more chips.")
            return

        self.bets[clicked_key] = self.bets.get(clicked_key, 0) + add_amt
        self.refresh_ui(f"Placed ${add_amt:,} on {self._format_bet_name(clicked_key)}.")

    @staticmethod
    def _format_bet_name(key: tuple[str, object]) -> str:
        btype, target = key
        names = {
            "straight": f"Straight {target}",
            "col1": "1st Column (2:1)",
            "col2": "2nd Column (2:1)",
            "col3": "3rd Column (2:1)",
            "doz1": "1st 12",
            "doz2": "2nd 12",
            "doz3": "3rd 12",
            "low": "1–18",
            "high": "19–36",
            "even": "EVEN",
            "odd": "ODD",
            "red": "RED",
            "black": "BLACK",
        }
        return names.get(btype, str(key))

    def on_clear_bets(self):
        if self.spinning:
            return
        self.bets.clear()
        self.refresh_ui("Cleared all bets from the table.")

    def on_spin(self):
        if self.spinning:
            return
        wager = self.total_table_bet()
        if wager <= 0:
            messagebox.showwarning("No Bets", "Place at least one chip on the table before spinning.")
            return
        if wager > self.controller.bankroll:
            messagebox.showwarning("Invalid Bet", "Total table bet exceeds your bankroll.")
            return

        self.controller.set_bankroll(self.controller.bankroll - wager)
        self.spinning = True
        self.spin_btn.config(state="disabled")
        self.clear_btn.config(state="disabled")
        self.status_var.set("No more bets — Wheel spinning...")

        winning_num = random.choice(EUROPEAN_WHEEL_ORDER)
        idx = EUROPEAN_WHEEL_ORDER.index(winning_num)
        sector_deg = 360.0 / len(EUROPEAN_WHEEL_ORDER)
        target_angle = (self.wheel_angle + 720.0) - (idx * sector_deg)
        self._animate_spin(step=0, total_steps=28, start_angle=self.wheel_angle, end_angle=target_angle, winning_num=winning_num, wager=wager)

    def _animate_spin(self, step: int, total_steps: int, start_angle: float, end_angle: float, winning_num: int, wager: int):
        t = step / total_steps
        eased = 1.0 - ((1.0 - t) ** 3)
        self.wheel_angle = start_angle + (end_angle - start_angle) * eased
        self._draw_wheel(self.wheel_angle)

        if step < total_steps:
            self.after(35, lambda: self._animate_spin(step + 1, total_steps, start_angle, end_angle, winning_num, wager))
        else:
            self._finish_spin(winning_num, wager)

    def _finish_spin(self, winning_num: int, wager: int):
        total_returned = 0
        for key, amt in self.bets.items():
            won, mult = evaluate_bet(key[0], key[1], winning_num)
            if won:
                total_returned += amt * mult

        self.controller.set_bankroll(self.controller.bankroll + total_returned)
        self.last_winning_num = winning_num
        self.history.insert(0, winning_num)
        self.history = self.history[:10]

        color_name = "GREEN" if winning_num == 0 else ("RED" if winning_num in RED_NUMBERS else "BLACK")
        self.result_badge.config(text=str(winning_num), bg=roulette_color(winning_num))
        self.history_label.config(text="  ".join(str(n) for n in self.history))

        net = total_returned - wager
        if total_returned > 0:
            msg = f"{winning_num} {color_name}! Won ${total_returned:,} (Net: {'+' if net >= 0 else ''}${net:,})."
        else:
            msg = f"{winning_num} {color_name}. Lost ${wager:,}."

        self.bets.clear()
        self.spinning = False
        self.clear_btn.config(state="normal")
        self.spin_btn.config(state="normal" if self.controller.bankroll > 0 else "disabled")
        self.refresh_ui(msg)

    def _draw_wheel(self, angle_deg: float):
        self.wheel_canvas.delete("all")
        cx, cy, r_outer, r_inner = 125, 125, 114, 72
        n = len(EUROPEAN_WHEEL_ORDER)
        sweep = 360.0 / n

        self.wheel_canvas.create_oval(cx - r_outer - 6, cy - r_outer - 6, cx + r_outer + 6, cy + r_outer + 6, fill="#451a03", outline=GOLD, width=2)

        for i, num in enumerate(EUROPEAN_WHEEL_ORDER):
            start = angle_deg + i * sweep - sweep / 2
            fill = roulette_color(num)
            self.wheel_canvas.create_arc(
                cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer,
                start=start, extent=sweep, fill=fill, outline="#fde68a", width=1,
            )
            mid_rad = math.radians(start + sweep / 2)
            tx = cx + ((r_outer + r_inner) / 2) * math.cos(mid_rad)
            ty = cy - ((r_outer + r_inner) / 2) * math.sin(mid_rad)
            self.wheel_canvas.create_text(tx, ty, text=str(num), fill="#ffffff", font=("Helvetica", 7, "bold"))

        self.wheel_canvas.create_oval(cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner, fill="#292524", outline=GOLD, width=2)
        self.wheel_canvas.create_oval(cx - 20, cy - 20, cx + 20, cy + 20, fill=GOLD, outline="#78350f", width=2)
        self.wheel_canvas.create_polygon(cx - 7, 4, cx + 7, 4, cx, 18, fill="#fde047", outline="#111827")

    def _draw_betting_table(self):
        self.table_canvas.delete("all")
        self._spot_rects.clear()

        cw = max(self.table_canvas.winfo_width(), 540)
        ch = max(self.table_canvas.winfo_height(), 250)

        pad_x, pad_y = 10, 10
        usable_w = cw - pad_x * 2
        usable_h = ch - pad_y * 2

        zero_w = max(36, int(usable_w * 0.08))
        col2to1_w = max(44, int(usable_w * 0.09))
        grid_w = usable_w - zero_w - col2to1_w
        cell_w = grid_w / 12.0

        num_h = usable_h * 0.56
        doz_h = usable_h * 0.22
        even_h = usable_h * 0.22

        x0 = pad_x + zero_w
        y0 = pad_y

        zx1, zy1, zx2, zy2 = pad_x, y0, x0, y0 + num_h
        self.table_canvas.create_rectangle(zx1, zy1, zx2, zy2, fill=ROULETTE_GREEN, outline="#fef08a", width=2)
        self.table_canvas.create_text((zx1 + zx2) / 2, (zy1 + zy2) / 2, text="0", fill="#ffffff", font=("Helvetica", 13, "bold"))
        self._spot_rects[("straight", 0)] = (zx1, zy1, zx2, zy2)

        for c_idx in range(12):
            for r_idx in range(3):
                num = c_idx * 3 + (3 - r_idx)
                nx1 = x0 + c_idx * cell_w
                ny1 = y0 + r_idx * (num_h / 3.0)
                nx2 = nx1 + cell_w
                ny2 = ny1 + (num_h / 3.0)

                is_win = (self.last_winning_num == num)
                fill = "#facc15" if is_win else roulette_color(num)
                fg = "#111827" if is_win else "#ffffff"

                self.table_canvas.create_rectangle(nx1, ny1, nx2, ny2, fill=fill, outline="#fef08a", width=1.5)
                self.table_canvas.create_text((nx1 + nx2) / 2, (ny1 + ny2) / 2, text=str(num), fill=fg, font=("Helvetica", 10, "bold"))
                self._spot_rects[("straight", num)] = (nx1, ny1, nx2, ny2)

        rx1 = x0 + grid_w
        rx2 = rx1 + col2to1_w
        for r_idx, col_key in enumerate(["col3", "col2", "col1"]):
            cy1 = y0 + r_idx * (num_h / 3.0)
            cy2 = cy1 + (num_h / 3.0)
            self.table_canvas.create_rectangle(rx1, cy1, rx2, cy2, fill=FELT_LIGHT, outline="#fef08a", width=1.5)
            self.table_canvas.create_text((rx1 + rx2) / 2, (cy1 + cy2) / 2, text="2:1", fill=CREAM, font=("Helvetica", 9, "bold"))
            self._spot_rects[(col_key, None)] = (rx1, cy1, rx2, cy2)

        dy1 = y0 + num_h
        dy2 = dy1 + doz_h
        dozens = [("doz1", "1st 12"), ("doz2", "2nd 12"), ("doz3", "3rd 12")]
        for idx, (d_key, d_label) in enumerate(dozens):
            dx1 = x0 + idx * (grid_w / 3.0)
            dx2 = dx1 + (grid_w / 3.0)
            self.table_canvas.create_rectangle(dx1, dy1, dx2, dy2, fill=FELT_LIGHT, outline="#fef08a", width=1.5)
            self.table_canvas.create_text((dx1 + dx2) / 2, (dy1 + dy2) / 2, text=d_label, fill=CREAM, font=("Helvetica", 10, "bold"))
            self._spot_rects[(d_key, None)] = (dx1, dy1, dx2, dy2)

        ey1 = dy2
        ey2 = ey1 + even_h
        even_bets = [
            ("low", "1–18", FELT_LIGHT, CREAM),
            ("even", "EVEN", FELT_LIGHT, CREAM),
            ("red", "♦ RED ♦", ROULETTE_RED, "#ffffff"),
            ("black", "♠ BLACK ♠", ROULETTE_BLACK, "#ffffff"),
            ("odd", "ODD", FELT_LIGHT, CREAM),
            ("high", "19–36", FELT_LIGHT, CREAM),
        ]
        ew = grid_w / 6.0
        for idx, (b_key, b_label, b_bg, b_fg) in enumerate(even_bets):
            bx1 = x0 + idx * ew
            bx2 = bx1 + ew
            self.table_canvas.create_rectangle(bx1, ey1, bx2, ey2, fill=b_bg, outline="#fef08a", width=1.5)
            self.table_canvas.create_text((bx1 + bx2) / 2, (ey1 + ey2) / 2, text=b_label, fill=b_fg, font=("Helvetica", 9, "bold"))
            self._spot_rects[(b_key, None)] = (bx1, ey1, bx2, ey2)

        for key, amt in self.bets.items():
            if key not in self._spot_rects:
                continue
            sx1, sy1, sx2, sy2 = self._spot_rects[key]
            cx, cy = (sx1 + sx2) / 2, (sy1 + sy2) / 2
            rad = 11
            self.table_canvas.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill="#fde047", outline="#111827", width=2)
            label = f"{amt // 1000}k" if amt >= 1000 else str(amt)
            self.table_canvas.create_text(cx, cy, text=label, fill="#111827", font=("Helvetica", 7, "bold"))


# ==============================================================================
# ROOT CASINO APPLICATION WITH MENU NAVIGATION & KEYBIND DISPATCH
# ==============================================================================
class CasinoApp(tk.Tk):
    def __init__(self, starting_bankroll: int = 1000):
        super().__init__()
        self.title("Royal Felt Casino — Blackjack, Roulette, Poker, Slots & Coin Flip")
        self.geometry("1020x610")
        self.minsize(860, 540)
        self.configure(bg=BG_DARK)

        self.bankroll = starting_bankroll
        self.reset_difficulty = "hard"
        self.bet_step = 10
        self.keybinds = {g: dict(acts) for g, acts in DEFAULT_KEYBINDS.items()}
        self.active_frame_name = "menu"

        self._build_menubar()

        container = tk.Frame(self, bg=BG_DARK)
        container.pack(fill="both", expand=True)
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        self.frames = {}
        for name, frame_cls in (
            ("menu", MainMenuFrame),
            ("blackjack", BlackjackFrame),
            ("roulette", RouletteFrame),
            ("holdem", TexasHoldemFrame),
            ("poker", PokerFrame),
            ("slots", SlotMachineFrame),
            ("coinflip", CoinFlipFrame),
        ):
            frame = frame_cls(container, self)
            self.frames[name] = frame
            frame.grid(row=0, column=0, sticky="nsew")

        self.bind_all("<KeyPress>", self._on_global_keypress)
        self.show_frame("menu")

    def _build_menubar(self):
        menubar = tk.Menu(self)
        game_menu = tk.Menu(menubar, tearoff=0)
        game_menu.add_command(label="Main Menu", command=lambda: self.show_frame("menu"))
        game_menu.add_separator()
        game_menu.add_command(label="Blackjack", command=lambda: self.show_frame("blackjack"))
        game_menu.add_command(label="European Roulette", command=lambda: self.show_frame("roulette"))
        game_menu.add_command(label="Texas Hold'em (2-Card Hole)", command=lambda: self.show_frame("holdem"))
        game_menu.add_command(label="Five-Card Draw Poker", command=lambda: self.show_frame("poker"))
        game_menu.add_command(label="Slot Machine (3 & 5 Reels)", command=lambda: self.show_frame("slots"))
        game_menu.add_command(label="Coin Flip (Heads or Tails)", command=lambda: self.show_frame("coinflip"))
        game_menu.add_separator()

        self.diff_var = tk.StringVar(value=self.reset_difficulty)
        diff_menu = tk.Menu(game_menu, tearoff=0)
        diff_menu.add_radiobutton(label="Easy", variable=self.diff_var, value="easy", command=self._sync_difficulty)
        diff_menu.add_radiobutton(label="Medium", variable=self.diff_var, value="medium", command=self._sync_difficulty)
        diff_menu.add_radiobutton(label="Hard (Default)", variable=self.diff_var, value="hard", command=self._sync_difficulty)
        game_menu.add_cascade(label="Reset Difficulty", menu=diff_menu)

        game_menu.add_command(label="Reset Bankroll ($1,000)", command=self.prompt_bankroll_reset)
        game_menu.add_separator()
        game_menu.add_command(label="Exit", command=self.destroy)
        menubar.add_cascade(label="Casino", menu=game_menu)
        self.config(menu=menubar)

    def _sync_difficulty(self):
        self.reset_difficulty = self.diff_var.get()

    def reset_keybinds_to_default(self):
        self.keybinds = {g: dict(acts) for g, acts in DEFAULT_KEYBINDS.items()}
        self.bet_step = 10

    def open_keybind_menu(self):
        KeybindConfigWindow(self, self)

    def prompt_bankroll_reset(self):
        BankrollResetMinigame(
            self,
            difficulty_key=self.reset_difficulty,
            on_success=self._apply_bankroll_reset,
        )

    def _apply_bankroll_reset(self):
        self.bankroll = 1000
        for frame in self.frames.values():
            if hasattr(frame, "refresh_ui"):
                frame.refresh_ui("Bankroll reset to $1,000.")

    def set_bankroll(self, amount: int):
        self.bankroll = max(0, int(amount))
        for frame in self.frames.values():
            if hasattr(frame, "refresh_ui"):
                frame.refresh_ui()

    def show_frame(self, name: str):
        self.active_frame_name = name
        frame = self.frames[name]
        frame.tkraise()
        if hasattr(frame, "refresh_ui"):
            frame.refresh_ui()

    def _on_global_keypress(self, event):
        focused = self.focus_get()
        if isinstance(focused, tk.Entry):
            return
        if isinstance(focused, tk.Toplevel) or (focused and isinstance(focused.winfo_toplevel(), KeybindConfigWindow)):
            return

        game_binds = self.keybinds.get(self.active_frame_name)
        if not game_binds:
            return

        pressed = event.keysym.lower()
        for action, bound_key in game_binds.items():
            if pressed == bound_key.lower():
                frame = self.frames.get(self.active_frame_name)
                if frame and hasattr(frame, "handle_hotkey"):
                    frame.handle_hotkey(action)
                return


if __name__ == "__main__":
    app = CasinoApp(starting_bankroll=1000)
    app.mainloop()