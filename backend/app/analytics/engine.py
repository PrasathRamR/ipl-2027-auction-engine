from __future__ import annotations

from app.analytics.gap_analyzer import compute_franchise_gap_urgency
from app.analytics.optimizer import (
    StaticLotMILPResult,
    compute_static_lot_milp,
    evaluate_active_lot,
)
from app.analytics.valuation import compute_scarcity_radar
from app.domain.enums import AuctionStatus
from app.domain.reducer import AuctionState
from app.domain.schemas import (
    FranchiseStateView,
    ScarcityRadarView,
    ValuationSnapshotView,
)


class WarRoomAnalyticsEngine:
    """Caches scarcity radar & lot-invariant MILP ceilings across intra-lot bid ticks."""

    def __init__(self) -> None:
        self._roster_epoch: int = 0
        self._scarcity_epoch: int = -1
        self._scarcity_cache: ScarcityRadarView | None = None
        self._static_milp_cache: dict[tuple[int, str, str], StaticLotMILPResult] = {}
        self._val_cache: dict[tuple[int, str], ValuationSnapshotView | None] = {}

    def invalidate(self, roster_changed: bool = True) -> None:
        self._val_cache.clear()
        if roster_changed:
            self._roster_epoch += 1
            self._scarcity_epoch = -1
            self._scarcity_cache = None
            self._static_milp_cache.clear()

    def get_scarcity_radar(self, state: AuctionState) -> ScarcityRadarView:
        if self._scarcity_cache is not None and self._scarcity_epoch == self._roster_epoch:
            if self._scarcity_cache.seq_id != state.last_seq_id:
                self._scarcity_cache = self._scarcity_cache.model_copy(
                    update={"seq_id": state.last_seq_id}
                )
            return self._scarcity_cache
        radar = compute_scarcity_radar(state)
        self._scarcity_epoch = self._roster_epoch
        self._scarcity_cache = radar
        return radar

    def get_franchise_views(self, state: AuctionState) -> list[FranchiseStateView]:
        views: list[FranchiseStateView] = []
        for f in state.franchises.values():
            v = f.to_view(state.config)
            v.archetype_gap_urgency = compute_franchise_gap_urgency(f, state.config)
            views.append(v)
        views.sort(key=lambda x: x.remaining_purse_lakhs, reverse=True)
        return views

    def get_active_valuation(
        self,
        state: AuctionState,
        target_franchise_code: str,
    ) -> ValuationSnapshotView | None:
        code = target_franchise_code.upper()
        if code not in state.franchises or state.active_lot is None:
            return None

        val_key = (state.last_seq_id, code)
        if val_key in self._val_cache:
            return self._val_cache[val_key]

        radar = self.get_scarcity_radar(state)
        player = state.players[str(state.active_lot.player_id)]
        static_key = (self._roster_epoch, str(player.id), code)
        cached_static = self._static_milp_cache.get(static_key)
        if cached_static is None:
            cached_static = compute_static_lot_milp(state, player, code, radar)
            if len(self._static_milp_cache) > 30:
                self._static_milp_cache.clear()
            self._static_milp_cache[static_key] = cached_static

        snap = evaluate_active_lot(state, code, radar, cached_static=cached_static)
        if len(self._val_cache) > 40:
            self._val_cache.clear()
        self._val_cache[val_key] = snap
        return snap

    def build_auction_summary(self, state: AuctionState) -> dict:
        players = list(state.players.values())
        sold = [p for p in players if p.auction_status == AuctionStatus.SOLD]
        unsold = [p for p in players if p.auction_status == AuctionStatus.UNSOLD]
        upcoming = [
            p
            for p in players
            if p.auction_status in {AuctionStatus.UPCOMING, AuctionStatus.RECALLED}
        ]
        total_spend = sum(p.sold_price_lakhs or 0 for p in sold)
        top_sale = max(sold, key=lambda p: p.sold_price_lakhs or 0, default=None)
        return {
            "season_code": state.config.season_code,
            "auction_name": state.config.auction_name,
            "auction_date": state.config.auction_date,
            "venue": state.config.venue,
            "total_players": len(players),
            "sold_count": len(sold),
            "unsold_count": len(unsold),
            "remaining_count": len(upcoming) + (1 if state.active_lot else 0),
            "total_auction_spend_lakhs": total_spend,
            "total_remaining_purse_lakhs": sum(
                f.remaining_purse_lakhs for f in state.franchises.values()
            ),
            "highest_sale": (
                {
                    "player_name": top_sale.full_name,
                    "franchise_code": top_sale.sold_to_franchise,
                    "price_lakhs": top_sale.sold_price_lakhs,
                }
                if top_sale
                else None
            ),
        }
