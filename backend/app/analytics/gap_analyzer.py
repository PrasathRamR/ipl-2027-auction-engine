from __future__ import annotations

from app.config import AuctionConfigData
from app.domain.reducer import FranchiseMutableState, PlayerMutableState


def compute_franchise_gap_urgency(
    franchise: FranchiseMutableState,
    config: AuctionConfigData,
) -> dict[str, float]:
    """Compute urgency score in [0.0, 1.0] for each of the 10 tactical archetypes.

    Urgency reflects how far current squad coverage sits below ideal starter +
    bench target, modulated by the franchise's home-venue profile weights.
    """
    urgencies: dict[str, float] = {}
    for arch in config.archetypes:
        target = config.ideal_starter_targets.get(arch, 1.5)
        current = franchise.archetype_coverage.get(arch, 0.0)
        venue_w = franchise.venue_profile_weights.get(arch, 1.0)

        deficit = max(0.0, target - current)
        # Normalize deficit relative to target; keep small residual depth value up to target + 0.5
        if deficit > 0:
            raw = min(1.0, (deficit / max(0.5, target)) * 1.15)
        else:
            # Backup depth tail value
            surplus = current - target
            raw = max(0.03, 0.16 * max(0.0, 1.0 - surplus / 1.2))

        urgencies[arch] = round(min(1.0, raw * (0.65 + 0.35 * venue_w)), 3)
    return urgencies


def marginal_squad_gain(
    franchise: FranchiseMutableState,
    player: PlayerMutableState,
    config: AuctionConfigData,
    urgencies: dict[str, float] | None = None,
) -> float:
    """Estimate marginal Playing-XII + bench gain [0.0, ~2.5] from adding player to franchise."""
    if franchise.squad_count >= config.max_squad_size:
        return 0.0
    if player.is_overseas and franchise.overseas_count >= config.max_overseas:
        return 0.0

    gap_map = urgencies if urgencies is not None else compute_franchise_gap_urgency(franchise, config)
    vorp_norm = player.metrics.vorp_overall / 10.0

    role_fit_score = 0.0
    for arch, weight in player.tactical_archetypes.items():
        venue_w = franchise.venue_profile_weights.get(arch, 1.0)
        role_fit_score += weight * gap_map.get(arch, 0.1) * venue_w

    # Indian domestic flexibility premium when overseas slots are scarce
    open_os = max(0, config.max_overseas - franchise.overseas_count)
    nationality_bonus = 0.14 if (not player.is_overseas and open_os <= 2) else 0.0

    # Slight extra urgency if team still needs to hit min_squad_size (18)
    min_slot_bonus = 0.08 if franchise.squad_count < config.min_squad_size else 0.0

    gain = player.metrics.availability_factor * (
        0.42 * vorp_norm + 0.78 * role_fit_score + nationality_bonus + min_slot_bonus
    )
    return round(max(0.0, gain), 4)
