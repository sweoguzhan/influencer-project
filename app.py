"""TikTok Micro-Influencer Avcısı — Streamlit dashboard.

Çalıştırmak için:
    pip install -r requirements.txt
    streamlit run app.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

import scoring
from tiktok_client import aggregate_videos, get_client

# Kullanıcının paylaştığı varsayılan keyword'ler
DEFAULT_KEYWORDS = [
    "Benimle Kilo Verin",
    "Diyete Giriyorum",
    "Kilo Veriyorum",
    "Bir Günde Neler Yiyorum",
    "Nasıl Kilo Verdim",
    "Diyete Başlıyoruz",
    "Birlikte Kilo Veriyoruz",
    "Tartı Sonucum",
    "Kilo Verdim",
    "Sağlıklı Beslenme Sürecim",
]

st.set_page_config(page_title="TikTok Micro-Influencer Avcısı", page_icon="🎯", layout="wide")
st.title("🎯 TikTok Micro-Influencer Avcısı")
st.caption(
    "Belirli keyword'lerde içerik üreten, az takipçili ama yüksek etkileşimli "
    "creator'ları bul — marketing için biçilmiş kaftan."
)

# --------------------------------------------------------------------------- #
# Sidebar — ayarlar
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("⚙️ Ayarlar")

    source_label = st.radio(
        "Veri kaynağı",
        ["Örnek veri (anında çalışır)", "Canlı TikTok (deneysel)"],
        help=(
            "Örnek veri: API/internet gerekmez, dashboard'u test etmek için. "
            "Canlı: ücretsiz TikTokApi kütüphanesi — bloklanabilir, ms_token gerekir."
        ),
    )
    source = "live" if source_label.startswith("Canlı") else "sample"

    ms_token = ""
    if source == "live":
        ms_token = st.text_input(
            "ms_token (cookie)",
            type="password",
            help="tiktok.com > DevTools > Application > Cookies > ms_token değeri.",
        )
        st.info("Canlı mod TikTok tarafından bloklanırsa örnek veriye geç.")

    count = st.slider("Keyword başına çekilecek video", 10, 100, 30, step=10)

    st.divider()
    st.subheader("🔎 Micro-influencer filtresi")
    min_f, max_f = st.slider(
        "Takipçi aralığı", 0, 500_000, (1_000, 50_000), step=1_000
    )
    min_eng = st.slider("Min. etkileşim %", 0.0, 20.0, 3.0, step=0.5)
    min_vids = st.slider("Min. eşleşen video", 1, 5, 1)

# --------------------------------------------------------------------------- #
# Keyword girişi
# --------------------------------------------------------------------------- #
st.subheader("📝 Keyword'ler")
kw_text = st.text_area(
    "Her satıra bir keyword/ifade:",
    value="\n".join(DEFAULT_KEYWORDS),
    height=180,
)
keywords = [k.strip() for k in kw_text.splitlines() if k.strip()]

run = st.button("🚀 Tara", type="primary", use_container_width=True)

# --------------------------------------------------------------------------- #
# Çalıştır
# --------------------------------------------------------------------------- #
if run:
    if not keywords:
        st.warning("En az bir keyword gir.")
        st.stop()

    client = get_client(source, ms_token=ms_token or None)
    all_videos = []
    progress = st.progress(0.0, text="Veri çekiliyor...")
    errors = []
    for i, kw in enumerate(keywords):
        try:
            vids = client.fetch_by_keyword(kw, count=count)
            all_videos.extend(vids)
        except Exception as e:  # noqa: BLE001 — canlı kaynak kırılgan, kullanıcıya göster
            errors.append(f"'{kw}': {e}")
        progress.progress((i + 1) / len(keywords), text=f"İşlenen: {kw}")
    progress.empty()

    if errors:
        with st.expander(f"⚠️ {len(errors)} keyword'de hata oluştu"):
            for e in errors:
                st.text(e)

    if not all_videos:
        st.error(
            "Hiç veri çekilemedi. Canlı mod bloklanmış olabilir — "
            "sol menüden 'Örnek veri'ye geçip dashboard'u test edebilirsin."
        )
        st.stop()

    creators = aggregate_videos(all_videos)
    df = scoring.to_dataframe(creators)
    st.session_state["df"] = df
    st.session_state["n_videos"] = len(all_videos)

# --------------------------------------------------------------------------- #
# Sonuçlar
# --------------------------------------------------------------------------- #
if "df" in st.session_state:
    df: pd.DataFrame = st.session_state["df"]
    filtered = scoring.filter_micro(
        df,
        min_followers=min_f,
        max_followers=max_f,
        min_engagement_pct=min_eng,
        min_videos=min_vids,
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Çekilen video", st.session_state.get("n_videos", 0))
    c2.metric("Bulunan creator", len(df))
    c3.metric("Filtreye uyan", len(filtered))
    c4.metric(
        "Ort. etkileşim % (filtreli)",
        f"{filtered['Etkileşim %'].mean():.1f}" if not filtered.empty else "—",
    )

    st.subheader("🎯 Avlanacak micro-influencer'lar")
    st.caption("Skora göre sıralı — yüksek etkileşim + küçük hesap = üstte.")

    with st.expander("ℹ️ Metrikler ne anlama geliyor?"):
        st.markdown(
            r"""
**Etkileşim %** = içeriği gerçekten ilgi çekip çekmediğinin ölçüsü:

$$\text{Etkileşim \%} = \frac{\text{ort. beğeni} + \text{yorum} + \text{paylaşım}}{\text{ort. izlenme}} \times 100$$

Yani bir videoyu izleyen **100 kişiden kaçı tepki vermiş**.
Kaba kıyas: **%1–3 normal · %3–6 iyi · %6+ çok iyi**.
Takipçiye göre değil izlenmeye göre bakarız — böylece *az takipçili ama içeriği patlayan*
kişiyi yakalarız.

**Reach (izlenme/takipçi)** = içeriğin takipçi kitlesini ne kadar aştığı. >1 ise viral eğilim var.

**Skor** = etkileşim %'sine ek olarak "küçük hesap bonusu" + reach oranını katar;
~10K takipçideki micro-influencer'ları üste taşır. (Skor ≠ ham etkileşim %.)
            """
        )
    st.dataframe(
        filtered,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Profil": st.column_config.LinkColumn("Profil", display_text="aç ↗"),
            "Skor": st.column_config.ProgressColumn(
                "Skor", min_value=0, max_value=float(max(df["Skor"].max(), 1)), format="%.1f"
            ),
        },
    )

    st.download_button(
        "⬇️ Filtreli listeyi CSV indir",
        data=filtered.to_csv(index=False).encode("utf-8-sig"),
        file_name="micro_influencers.csv",
        mime="text/csv",
    )

    with st.expander("📋 Tüm creator'lar (filtresiz)"):
        st.dataframe(df, use_container_width=True, hide_index=True)
else:
    st.info("👈 Ayarları yap, keyword'leri kontrol et ve **Tara**'ya bas.")
