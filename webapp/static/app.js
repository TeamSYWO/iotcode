// Henter /api/rooms hvert 3. sekund og tegner siden igen.
const REFRESH_MS = 3000;
const LABELS = { inde: "På værelset", ude: "Ude af værelset", alarm: "⚠ FALDALARM!" };

let rooms = [];
let filter = "all";
let simulated = null;   // værelsesnummer med simuleret alarm (kun i browseren, gemmes ikke)
let simulatedAt = null;
let soundOn = false;
try { soundOn = localStorage.getItem("sound") === "1"; } catch (e) {}

const $ = (id) => document.getElementById(id);

function ago(iso) {
  if (!iso) return "Ingen data";
  const min = Math.floor((Date.now() - new Date(iso)) / 60000);
  if (min < 1) return "Lige nu";
  if (min < 60) return `For ${min} min siden`;
  const h = Math.floor(min / 60);
  if (h < 24) return `For ${h} ${h === 1 ? "time" : "timer"} siden`;
  const d = Math.floor(h / 24);
  return `For ${d} ${d === 1 ? "dag" : "dage"} siden`;
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function current() {
  // Server-data + evt. simuleret alarm
  return rooms.map((r) =>
    r.room === simulated ? { ...r, status: "alarm", since: simulatedAt, simulated: true } : r
  );
}

function render() {
  const all = current();
  const floor = $("floor").value;
  const onFloor = all.filter((r) => !floor || r.floor === floor);
  const count = (s) => onFloor.filter((r) => r.status === s).length;

  $("n-total").textContent = onFloor.length;
  $("n-alarm").textContent = count("alarm");
  $("n-inde").textContent = count("inde");
  $("n-ude").textContent = count("ude");
  $("c-all").textContent = onFloor.length;
  $("c-alarm").textContent = count("alarm");
  $("c-ude").textContent = count("ude");
  $("c-inde").textContent = count("inde");
  document.querySelector(".stat-alarm").classList.toggle("on", count("alarm") > 0);

  // Banner viser alle alarmer, uanset filter
  const alarms = all.filter((r) => r.status === "alarm");
  $("banner").hidden = alarms.length === 0;
  $("banner-sub").textContent = "Udløst på: " +
    alarms.map((r) => `Værelse ${r.room} (${r.resident})${r.simulated ? " - SIMULERET" : ""}`).join(", ");

  // Alarmer altid først
  const shown = onFloor
    .filter((r) => filter === "all" || r.status === filter)
    .sort((a, b) => (b.status === "alarm") - (a.status === "alarm") || a.room.localeCompare(b.room, "da", { numeric: true }));

  $("grid").innerHTML = shown.length ? shown.map((r) => `
    <article class="card ${r.status}">
      <div class="card-head">
        <div><div class="card-label">Værelse</div><div class="card-room">${esc(r.room)}</div></div>
        <span class="badge ${r.status}">${LABELS[r.status]}</span>
      </div>
      <div class="resident">👤 ${esc(r.resident)}</div>
      <div class="floor">Etage: ${esc(r.floor)}</div>
      <div class="card-foot">
        <span>🕒 ${r.status === "alarm" ? ago(r.since) + " (Fald registreret)" : ago(r.since)}</span>
      </div>
    </article>`).join("") : `<div class="empty muted">Ingen værelser matcher filteret.</div>`;

  updateSound(alarms.length > 0);
}

function fillFloors() {
  const sel = $("floor");
  const floors = [...new Set(rooms.map((r) => r.floor))];
  const have = [...sel.options].map((o) => o.value);
  floors.filter((f) => !have.includes(f)).forEach((f) => sel.add(new Option(f, f)));
}

async function refresh() {
  try {
    const res = await fetch("/api/rooms", { cache: "no-store" });
    if (!res.ok) throw new Error(res.status);
    rooms = (await res.json()).rooms;
    $("error").hidden = true;
    fillFloors();
  } catch (e) {
    $("error").hidden = false;
  }
  render();
}

// ---------- Lyd (bip mens der er en alarm) ----------
let audio = null, beepTimer = null;
function beep() {
  audio = audio || new AudioContext();
  const osc = audio.createOscillator(), gain = audio.createGain();
  osc.frequency.value = 880;
  gain.gain.value = 0.2;
  osc.connect(gain).connect(audio.destination);
  osc.start();
  osc.stop(audio.currentTime + 0.25);
}
function updateSound(alarm) {
  const want = soundOn && alarm;
  if (want && !beepTimer) { beep(); beepTimer = setInterval(beep, 1000); }
  if (!want && beepTimer) { clearInterval(beepTimer); beepTimer = null; }
}
function paintSoundBtn() { $("sound").textContent = soundOn ? "🔊 Lyd Til" : "🔇 Lyd Fra"; }

$("sound").addEventListener("click", () => {
  soundOn = !soundOn;
  try { localStorage.setItem("sound", soundOn ? "1" : "0"); } catch (e) {}
  paintSoundBtn();
  render();
});

// ---------- Simulering (kun visuelt, skriver intet i databasen) ----------
$("simulate").addEventListener("click", () => {
  if (simulated) { simulated = null; $("simulate").textContent = "⚠ Simulér Faldalarm"; }
  else if (rooms.length) {
    const candidates = rooms.filter((r) => r.status !== "alarm");
    simulatedAt = new Date().toISOString();
    simulated = (candidates.length ? candidates : rooms)[Math.floor(Math.random() * (candidates.length || rooms.length))].room;
    $("simulate").textContent = "✖ Stop Simulering";
  }
  render();
});

// ---------- Filtre ----------
document.querySelectorAll(".chip").forEach((chip) =>
  chip.addEventListener("click", () => {
    document.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    filter = chip.dataset.filter;
    render();
  })
);
$("floor").addEventListener("change", render);
$("show-alarms").addEventListener("click", () => {
  document.querySelector('.chip[data-filter="alarm"]').click();
  $("grid").scrollIntoView({ behavior: "smooth" });
});

// ---------- CSV-datoer: standard = sidste 30 dage ----------
const iso = (d) => new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); // lokal dato
$("to").value = iso(new Date());
$("from").value = iso(new Date(Date.now() - 30 * 86400000));

paintSoundBtn();
refresh();
setInterval(refresh, REFRESH_MS);
