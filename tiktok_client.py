"""TikTok veri çekme katmanı.

Bu dosya, dashboard'un geri kalanından bağımsız olarak veriyi nereden çektiğini
soyutlar. Bugün ücretsiz/örnek veriyle başlıyoruz; ileride Apify, EnsembleData
veya RapidAPI gibi ücretli bir kaynağa geçmek istersen SADECE bu dosyayı
değiştirmen yeterli — app.py'a dokunmana gerek yok.

Veri modeli:
    VideoResult  -> tek bir videonun metrikleri + sahibi
    CreatorResult-> bir kullanıcının tüm videolarından toplanmış profil özeti

Akış: keyword -> videolar -> sahiplerine göre grupla -> CreatorResult listesi
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Iterable


# --------------------------------------------------------------------------- #
# Veri modelleri
# --------------------------------------------------------------------------- #
@dataclass
class VideoResult:
    video_id: str
    keyword: str
    author_username: str
    author_followers: int
    views: int
    likes: int
    comments: int
    shares: int
    caption: str = ""
    url: str = ""


@dataclass
class CreatorResult:
    username: str
    followers: int
    video_count: int = 0
    total_views: int = 0
    total_likes: int = 0
    total_comments: int = 0
    total_shares: int = 0
    keywords: set[str] = field(default_factory=set)
    sample_caption: str = ""
    profile_url: str = ""

    @property
    def avg_views(self) -> float:
        return self.total_views / self.video_count if self.video_count else 0.0

    @property
    def avg_engagement(self) -> float:
        """Video başına ortalama (beğeni + yorum + paylaşım)."""
        if not self.video_count:
            return 0.0
        return (self.total_likes + self.total_comments + self.total_shares) / self.video_count


def aggregate_videos(videos: Iterable[VideoResult]) -> list[CreatorResult]:
    """Video listesini kullanıcı bazında özetle."""
    by_user: dict[str, CreatorResult] = {}
    for v in videos:
        c = by_user.get(v.author_username)
        if c is None:
            c = CreatorResult(
                username=v.author_username,
                followers=v.author_followers,
                profile_url=f"https://www.tiktok.com/@{v.author_username}",
            )
            by_user[v.author_username] = c
        c.followers = max(c.followers, v.author_followers)  # en güncel/yüksek değer
        c.video_count += 1
        c.total_views += v.views
        c.total_likes += v.likes
        c.total_comments += v.comments
        c.total_shares += v.shares
        c.keywords.add(v.keyword)
        if not c.sample_caption and v.caption:
            c.sample_caption = v.caption
    return list(by_user.values())


# --------------------------------------------------------------------------- #
# Veri kaynakları
# --------------------------------------------------------------------------- #
class BaseClient:
    def fetch_by_keyword(self, keyword: str, count: int = 30) -> list[VideoResult]:
        raise NotImplementedError

    def fetch_many(self, keywords: list[str], count: int = 30) -> list[VideoResult]:
        out: list[VideoResult] = []
        for kw in keywords:
            out.extend(self.fetch_by_keyword(kw, count=count))
        return out


class SampleClient(BaseClient):
    """API key / internet gerektirmeyen, deterministik örnek veri üretir.

    Amaç: dashboard'u ve skorlama mantığını gerçek veriye bağlı kalmadan
    anında test edebilmek. Üretilen sayılar rastgele değil, keyword+index'ten
    türetilir; yani her çalıştırmada aynı sonucu verir.
    """

    _FIRST = ["ayse", "elif", "zeynep", "mert", "can", "deniz", "ece", "burak",
              "selin", "kerem", "naz", "emre", "irem", "baris", "sude", "yusuf"]
    _SUFFIX = ["fit", "diyet", "saglik", "mutfak", "life", "_tr", "official", "günlük",
               "wellness", "lezzet", "kilo", "form"]

    def _h(self, *parts: str) -> int:
        raw = "::".join(parts).encode("utf-8")
        return int(hashlib.sha256(raw).hexdigest(), 16)

    def fetch_by_keyword(self, keyword: str, count: int = 30) -> list[VideoResult]:
        videos: list[VideoResult] = []
        # her keyword için ~8-15 farklı kullanıcı üretelim
        n_users = 8 + self._h(keyword, "users") % 8
        for i in range(n_users):
            seed = self._h(keyword, str(i))
            uname = (
                self._FIRST[seed % len(self._FIRST)]
                + self._SUFFIX[(seed >> 8) % len(self._SUFFIX)]
                + str(seed % 97)
            )
            # takipçi: çoğunluk micro aralıkta (500 - 120k), bazıları büyük
            followers = 500 + (seed % 120_000)
            if seed % 11 == 0:
                followers += 400_000  # ara sıra büyük hesap
            # bu kullanıcının bu keyword'de 1-4 videosu olsun
            n_vids = 1 + (seed >> 4) % 4
            for j in range(n_vids):
                vseed = self._h(keyword, str(i), str(j))
                # engagement oranını kullanıcıya bağlı tutalım (küçük hesaplar daha yüksek)
                base_er = 0.04 + (seed % 100) / 1000.0  # %4 - %14 arası
                if followers > 200_000:
                    base_er *= 0.4  # büyük hesaplarda oran düşer
                views = 1_000 + vseed % 500_000
                likes = int(views * base_er)
                comments = int(likes * (0.02 + (vseed % 50) / 1000.0))
                shares = int(likes * (0.05 + (vseed % 30) / 1000.0))
                videos.append(
                    VideoResult(
                        video_id=f"{abs(vseed) % 10**18}",
                        keyword=keyword,
                        author_username=uname,
                        author_followers=followers,
                        views=views,
                        likes=likes,
                        comments=comments,
                        shares=shares,
                        caption=f"{keyword} #{['diyet','saglik','kilo','fit'][vseed % 4]}",
                        url=f"https://www.tiktok.com/@{uname}/video/{abs(vseed) % 10**18}",
                    )
                )
        return videos[: count * 2]  # keyword başına makul üst sınır


class TikTokApiClient(BaseClient):
    """Ücretsiz, resmi-olmayan TikTokApi (davidteather) kütüphanesini kullanır.

    NOT: Bu kaynak TikTok'un bot korumasına takılabilir. Çalışması için:
        pip install TikTokApi playwright
        python -m playwright install chromium
    ve tarayıcıdan alınan bir `ms_token` cookie değeri gerekir
    (tiktok.com'a girip geliştirici araçları > Application > Cookies > ms_token).

    Search endpoint'i zaman zaman TikTok tarafından kısıtlanır; boş dönerse
    dashboard kullanıcıyı örnek-veri moduna yönlendirir.
    """

    def __init__(self, ms_token: str | None = None):
        self.ms_token = ms_token

    def fetch_by_keyword(self, keyword: str, count: int = 30) -> list[VideoResult]:
        import asyncio

        return asyncio.run(self._fetch_async(keyword, count))

    async def _fetch_async(self, keyword: str, count: int) -> list[VideoResult]:
        from TikTokApi import TikTokApi  # lazy import — kütüphane yoksa örnek mod çalışsın

        out: list[VideoResult] = []
        ms_tokens = [self.ms_token] if self.ms_token else None
        async with TikTokApi() as api:
            await api.create_sessions(
                ms_tokens=ms_tokens,
                num_sessions=1,
                sleep_after=3,
                browser="chromium",
            )
            async for video in api.search.videos(keyword, count=count):
                d = video.as_dict
                author = d.get("author", {}) or {}
                stats = d.get("stats", {}) or {}
                author_stats = d.get("authorStats", {}) or {}
                uname = author.get("uniqueId") or author.get("nickname") or "unknown"
                out.append(
                    VideoResult(
                        video_id=str(d.get("id", "")),
                        keyword=keyword,
                        author_username=uname,
                        author_followers=int(author_stats.get("followerCount", 0) or 0),
                        views=int(stats.get("playCount", 0) or 0),
                        likes=int(stats.get("diggCount", 0) or 0),
                        comments=int(stats.get("commentCount", 0) or 0),
                        shares=int(stats.get("shareCount", 0) or 0),
                        caption=d.get("desc", "") or "",
                        url=f"https://www.tiktok.com/@{uname}/video/{d.get('id','')}",
                    )
                )
        return out


def get_client(source: str, ms_token: str | None = None) -> BaseClient:
    """Dashboard'un seçtiği kaynağa göre doğru client'ı döndürür."""
    if source == "live":
        return TikTokApiClient(ms_token=ms_token)
    return SampleClient()
