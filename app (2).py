"""
Aplikasi Daftar Tugas Harian (To-Do List) berbasis Session State.

Fitur:
- Tambah, selesaikan, dan hapus tugas
- Tenggat waktu (tanggal + jam) dengan format AM/PM
- Notifikasi: tugas terlambat & tugas yang segera jatuh tempo
- Filter dan ringkasan tugas

Jalankan dengan:  streamlit run app.py
"""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import streamlit as st

# ----------------------------------------------------------------------
# Konfigurasi
# ----------------------------------------------------------------------
st.set_page_config(page_title="Daftar Tugas Harian", page_icon="✅", layout="centered")

FORMAT_TENGGAT = "%d %b %Y, %I:%M %p"  # contoh: 05 Dec 2026, 03:30 PM

ZONA_WAKTU = {
    "WIB (Asia/Jakarta)": "Asia/Jakarta",
    "WITA (Asia/Makassar)": "Asia/Makassar",
    "WIT (Asia/Jayapura)": "Asia/Jayapura",
    "UTC": "UTC",
}


# ----------------------------------------------------------------------
# Session State
# ----------------------------------------------------------------------
def init_state():
    """Siapkan semua variabel di session state (hanya sekali)."""
    st.session_state.setdefault("tasks", [])        # daftar tugas
    st.session_state.setdefault("next_id", 1)       # id tugas berikutnya
    st.session_state.setdefault("notified", set())  # (id, jenis) yang sudah dinotifikasi


init_state()


# ----------------------------------------------------------------------
# Fungsi logika
# ----------------------------------------------------------------------
def sekarang() -> datetime:
    tz = ZoneInfo(ZONA_WAKTU[st.session_state.get("zona", "WIB (Asia/Jakarta)")])
    return datetime.now(tz)


def ke_24_jam(jam_12: int, ampm: str) -> int:
    """Ubah jam format 12 jam (1-12) + AM/PM menjadi jam 24 jam (0-23)."""
    jam = jam_12 % 12
    return jam + 12 if ampm == "PM" else jam


def tambah_tugas(judul: str, tenggat: datetime | None):
    st.session_state.tasks.append(
        {
            "id": st.session_state.next_id,
            "judul": judul.strip(),
            "tenggat": tenggat,
            "selesai": False,
            "dibuat": sekarang(),
        }
    )
    st.session_state.next_id += 1


def toggle_tugas(task_id: int):
    for t in st.session_state.tasks:
        if t["id"] == task_id:
            t["selesai"] = not t["selesai"]
            break


def hapus_tugas(task_id: int):
    st.session_state.tasks = [t for t in st.session_state.tasks if t["id"] != task_id]
    st.session_state.notified = {n for n in st.session_state.notified if n[0] != task_id}


def hapus_yang_selesai():
    st.session_state.tasks = [t for t in st.session_state.tasks if not t["selesai"]]


def status_tugas(t: dict, now: datetime, batas_menit: int) -> str:
    """Kembalikan: selesai | terlambat | segera | terjadwal | tanpa_tenggat"""
    if t["selesai"]:
        return "selesai"
    if t["tenggat"] is None:
        return "tanpa_tenggat"
    selisih = t["tenggat"] - now
    if selisih < timedelta(0):
        return "terlambat"
    if selisih <= timedelta(minutes=batas_menit):
        return "segera"
    return "terjadwal"


def format_sisa_waktu(selisih: timedelta) -> str:
    total_menit = int(abs(selisih.total_seconds()) // 60)
    hari, sisa = divmod(total_menit, 1440)
    jam, menit = divmod(sisa, 60)
    bagian = []
    if hari:
        bagian.append(f"{hari} hari")
    if jam:
        bagian.append(f"{jam} jam")
    if menit or not bagian:
        bagian.append(f"{menit} menit")
    return " ".join(bagian)


LABEL_STATUS = {
    "selesai": "✅ Selesai",
    "terlambat": "🔴 Terlambat",
    "segera": "🟠 Segera",
    "terjadwal": "🟢 Terjadwal",
    "tanpa_tenggat": "⚪ Tanpa tenggat",
}


# ----------------------------------------------------------------------
# Sidebar: pengaturan
# ----------------------------------------------------------------------
with st.sidebar:
    st.header("⚙️ Pengaturan")
    st.selectbox("Zona waktu", list(ZONA_WAKTU.keys()), key="zona")
    st.selectbox(
        "Ingatkan sebelum tenggat",
        [15, 30, 60, 120, 180],
        index=2,
        format_func=lambda m: f"{m} menit" if m < 60 else f"{m // 60} jam",
        key="batas_menit",
    )
    st.caption(f"Waktu sekarang: {sekarang().strftime(FORMAT_TENGGAT)}")
    st.divider()
    st.button("🧹 Hapus semua yang selesai", on_click=hapus_yang_selesai, use_container_width=True)


# ----------------------------------------------------------------------
# Notifikasi (diperbarui otomatis tiap 30 detik bila Streamlit mendukung)
# ----------------------------------------------------------------------
def panel_notifikasi():
    now = sekarang()
    batas = st.session_state.batas_menit
    terlambat, segera = [], []

    for t in st.session_state.tasks:
        status = status_tugas(t, now, batas)
        if status == "terlambat":
            terlambat.append(t)
            kunci = (t["id"], "terlambat")
            if kunci not in st.session_state.notified:
                st.session_state.notified.add(kunci)
                st.toast(f"Tugas terlambat: {t['judul']}", icon="🔴")
        elif status == "segera":
            segera.append(t)
            kunci = (t["id"], "segera")
            if kunci not in st.session_state.notified:
                st.session_state.notified.add(kunci)
                sisa = format_sisa_waktu(t["tenggat"] - now)
                st.toast(f"{t['judul']} jatuh tempo dalam {sisa}", icon="🟠")

    if terlambat:
        daftar = ", ".join(f"**{t['judul']}**" for t in terlambat)
        st.error(f"🔔 {len(terlambat)} tugas terlambat: {daftar}")
    if segera:
        daftar = ", ".join(
            f"**{t['judul']}** ({format_sisa_waktu(t['tenggat'] - now)} lagi)" for t in segera
        )
        st.warning(f"🔔 {len(segera)} tugas segera jatuh tempo: {daftar}")


if hasattr(st, "fragment"):
    panel_notifikasi = st.fragment(run_every=30)(panel_notifikasi)


# ----------------------------------------------------------------------
# Tampilan utama
# ----------------------------------------------------------------------
st.title("✅ Daftar Tugas Harian")

panel_notifikasi()

# --- Form tambah tugas ---
with st.form("form_tugas", clear_on_submit=True):
    judul = st.text_input("Tugas baru", placeholder="Contoh: Kirim laporan mingguan")
    pakai_tenggat = st.checkbox("Pakai tenggat waktu", value=True)

    kolom_tgl, kolom_jam, kolom_menit, kolom_ampm = st.columns([2.2, 1, 1, 1])
    tanggal = kolom_tgl.date_input("Tanggal", value=sekarang().date())
    jam_12 = kolom_jam.selectbox("Jam", list(range(1, 13)), index=8)
    menit = kolom_menit.selectbox("Menit", list(range(60)), format_func=lambda m: f"{m:02d}")
    ampm = kolom_ampm.selectbox("AM/PM", ["AM", "PM"], index=1)

    kirim = st.form_submit_button("➕ Tambah tugas", use_container_width=True)

if kirim:
    if not judul.strip():
        st.warning("Judul tugas tidak boleh kosong.")
    else:
        tenggat = None
        if pakai_tenggat:
            tz = ZoneInfo(ZONA_WAKTU[st.session_state.zona])
            tenggat = datetime.combine(tanggal, time(ke_24_jam(jam_12, ampm), menit), tzinfo=tz)
        tambah_tugas(judul, tenggat)
        st.rerun()

# --- Ringkasan ---
now = sekarang()
batas = st.session_state.batas_menit
tasks = st.session_state.tasks
statuses = {t["id"]: status_tugas(t, now, batas) for t in tasks}

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total", len(tasks))
m2.metric("Aktif", sum(1 for s in statuses.values() if s != "selesai"))
m3.metric("Selesai", sum(1 for s in statuses.values() if s == "selesai"))
m4.metric("Terlambat", sum(1 for s in statuses.values() if s == "terlambat"))

st.divider()

# --- Filter ---
filter_pilihan = st.radio(
    "Tampilkan",
    ["Semua", "Aktif", "Selesai", "Terlambat"],
    horizontal=True,
    label_visibility="collapsed",
)


def lolos_filter(t: dict) -> bool:
    s = statuses[t["id"]]
    if filter_pilihan == "Aktif":
        return s != "selesai"
    if filter_pilihan == "Selesai":
        return s == "selesai"
    if filter_pilihan == "Terlambat":
        return s == "terlambat"
    return True


# Urutkan: yang belum selesai dulu, lalu berdasarkan tenggat terdekat
def kunci_urut(t: dict):
    tanpa = t["tenggat"] is None
    return (t["selesai"], tanpa, t["tenggat"] or t["dibuat"])


tampil = sorted((t for t in tasks if lolos_filter(t)), key=kunci_urut)

# --- Daftar tugas ---
if not tasks:
    st.info("Belum ada tugas. Tambahkan tugas pertamamu di atas! 🚀")
elif not tampil:
    st.info("Tidak ada tugas untuk filter ini.")
else:
    for t in tampil:
        c_cek, c_isi, c_hapus = st.columns([0.7, 6, 1])

        c_cek.checkbox(
            "Selesai",
            value=t["selesai"],
            key=f"cek_{t['id']}",
            on_change=toggle_tugas,
            args=(t["id"],),
            label_visibility="collapsed",
        )

        judul_teks = f"~~{t['judul']}~~" if t["selesai"] else f"**{t['judul']}**"
        if t["tenggat"] is not None:
            info = f"⏰ {t['tenggat'].strftime(FORMAT_TENGGAT)}"
            if not t["selesai"]:
                selisih = t["tenggat"] - now
                if selisih < timedelta(0):
                    info += f" · terlambat {format_sisa_waktu(selisih)}"
                else:
                    info += f" · {format_sisa_waktu(selisih)} lagi"
        else:
            info = "Tanpa tenggat"
        c_isi.markdown(f"{judul_teks}  \n{LABEL_STATUS[statuses[t['id']]]} · {info}")

        c_hapus.button(
            "🗑️",
            key=f"hapus_{t['id']}",
            on_click=hapus_tugas,
            args=(t["id"],),
            help="Hapus tugas",
        )

st.caption("Data tersimpan di session state, jadi akan hilang saat halaman di-refresh atau sesi berakhir.")
