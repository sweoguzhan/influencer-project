"""Micro-influencer skorlama ve filtreleme mantığı.

Hedef: "az takipçili ama yüksek etkileşim alan" creator'ları üste taşımak.
Bunun anahtar metriği engagement rate (etkileşim oranı):

    engagement_rate = ortalama_etkileşim / ortalama_izlenme

İzlenmeye göre oran, takipçiden bağımsız olarak içeriğin gerçekten ilgi
çekip çekmediğini gösterir. 1000 takipçili biri 50k izlenme + %12 etkileşim
alıyorsa, 500k takipçili %1.5'lik bir hesaptan marketing için çok daha değerli.

Skor = engagement_rate * küçük-hesap bonusu (log ölçekli).
"""

from __future__ import annotations

import math

import pandas as pd

from tiktok_client import CreatorResult


def engagement_rate(c: CreatorResult) -> float:
    """Ortalama etkileşim / ortalama izlenme. İzlenme yoksa 0."""
    if c.avg_views <= 0:
        return 0.0
    return c.avg_engagement / c.avg_views


def reach_ratio(c: CreatorResult) -> float:
    """Ortalama izlenme / takipçi. >1 ise içerik takipçi kitlesini aşıyor (viral eğilim)."""
    if c.followers <= 0:
        return 0.0
    return c.avg_views / c.followers


def score(c: CreatorResult) -> float:
    """Marketing için 'avlanacak' creator skoru (0-100 civarı).

    Yüksek etkileşim oranını ödüllendirir; çok büyük hesapları hafifçe
    cezalandırır (amaç micro-influencer bulmak). Reach oranını da katar.
    """
    er = engagement_rate(c)
    rr = reach_ratio(c)
    # küçük hesap bonusu: 1k-50k arası en yüksek, çok büyük hesaplarda düşer
    if c.followers <= 0:
        size_bonus = 0.0
    else:
        # ~10k takipçide tepe yapan log-bell eğrisi
        x = math.log10(max(c.followers, 1))
        size_bonus = math.exp(-((x - 4.0) ** 2) / 2.0)  # 4.0 == 10^4 == 10k
    raw = (er * 0.7 + min(rr, 3.0) / 3.0 * 0.3) * (0.5 + size_bonus)
    return round(raw * 100, 2)


def to_dataframe(creators: list[CreatorResult]) -> pd.DataFrame:
    rows = []
    for c in creators:
        rows.append(
            {
                "Kullanıcı": c.username,
                "Takipçi": c.followers,
                "Video (eşleşen)": c.video_count,
                "Ort. İzlenme": round(c.avg_views),
                "Ort. Etkileşim": round(c.avg_engagement),
                "Etkileşim %": round(engagement_rate(c) * 100, 2),
                "Reach (izlenme/takipçi)": round(reach_ratio(c), 2),
                "Skor": score(c),
                "Keyword'ler": ", ".join(sorted(c.keywords)),
                "Profil": c.profile_url,
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("Skor", ascending=False).reset_index(drop=True)
    return df


def filter_micro(
    df: pd.DataFrame,
    min_followers: int = 1_000,
    max_followers: int = 50_000,
    min_engagement_pct: float = 3.0,
    min_videos: int = 1,
) -> pd.DataFrame:
    """Micro-influencer filtresi."""
    if df.empty:
        return df
    m = (
        (df["Takipçi"] >= min_followers)
        & (df["Takipçi"] <= max_followers)
        & (df["Etkileşim %"] >= min_engagement_pct)
        & (df["Video (eşleşen)"] >= min_videos)
    )
    return df[m].reset_index(drop=True)
