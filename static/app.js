const SESSION_KEY = "gomoku_form_config";
const POLL_INTERVAL = 1000;

function loadConfig() {
    try {
        return JSON.parse(localStorage.getItem(SESSION_KEY) || "{}");
    } catch {
        return {};
    }
}

function saveConfig(key, value) {
    const cfg = loadConfig();
    cfg[key] = value;
    localStorage.setItem(SESSION_KEY, JSON.stringify(cfg));
}

function applyConfig() {
    const cfg = loadConfig();
    const gameStarted = document.body.dataset.gameStarted === "true";
    if (gameStarted) return;
    for (const [key, value] of Object.entries(cfg)) {
        const el = document.querySelector(`[name="${key}"]`);
        if (el && (el.type !== "radio" || el.value === value)) {
            if (el.type === "radio") el.checked = true;
            else el.value = value;
        }
    }
    syncP2Role();
}

function syncP2Role() {
    const p1Val = document.querySelector('input[name="p1_role"]:checked')?.value || "先手";
    const p2Role = p1Val === "先手" ? "后手" : "先手";
    document.querySelectorAll('input[name="p2_role"]').forEach(r2 => {
        r2.checked = r2.value === p2Role;
    });
    const el = document.getElementById("p2-role-display");
    if (el) el.textContent = p2Role;
    const iconEl = document.getElementById("p2-icon");
    if (iconEl) iconEl.textContent = p2Role === "先手" ? "⚫" : "⚪";
}

document.addEventListener("DOMContentLoaded", () => {
    applyConfig();

    document.querySelectorAll(".form-save").forEach(el => {
        el.addEventListener("change", () => saveConfig(el.name, el.type === "radio" ? el.value : el.value));
        el.addEventListener("input", () => saveConfig(el.name, el.value));
    });

    const roleRadios = document.querySelectorAll('input[name="p1_role"]');
    roleRadios.forEach(r => r.addEventListener("change", () => {
        syncP2Role();
        saveConfig("p1_role", r.value);
        saveConfig("p2_role", r.value === "先手" ? "后手" : "先手");
    }));

    const startBtn = document.getElementById("btn-start");
    if (startBtn) {
        startBtn.addEventListener("click", async (e) => {
            e.preventDefault();
            const gameStarted = document.body.dataset.gameStarted === "true";
            const autoPlay = document.body.dataset.autoPlay === "true";

            if (!gameStarted) {
                const json = {
                    p1_role: document.querySelector('input[name="p1_role"]:checked')?.value || "先手",
                    p1_name: document.querySelector('input[name="p1_name"]')?.value || "",
                    p1_provider: document.querySelector('select[name="p1_provider"]')?.value || "",
                    p1_model: document.querySelector('input[name="p1_model"]')?.value || "",
                    p1_api_key: document.querySelector('input[name="p1_api_key"]')?.value || "",
                    p2_name: document.querySelector('input[name="p2_name"]')?.value || "",
                    p2_provider: document.querySelector('select[name="p2_provider"]')?.value || "",
                    p2_model: document.querySelector('input[name="p2_model"]')?.value || "",
                    p2_api_key: document.querySelector('input[name="p2_api_key"]')?.value || "",
                };

                showToast("正在测试模型连接...", "info");
                startBtn.disabled = true;

                try {
                    const resp = await fetch("/api/game/start", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify(json),
                    });
                    const data = await resp.json();

                    if (data.success) {
                        applyConfig();
                        showToast("测试通过，游戏开始", "success");
                        setTimeout(() => window.location.reload(), 1500);
                    } else {
                        showToast(data.error || "启动失败", "error");
                        startBtn.disabled = false;
                    }
                } catch (err) {
                    showToast("网络错误: " + err.message, "error");
                    startBtn.disabled = false;
                }
            } else if (autoPlay) {
                await fetch("/api/game/stop", { method: "POST" });
                window.location.reload();
            } else {
                await fetch("/api/game/continue", { method: "POST" });
                window.location.reload();
            }
        });
    }

    const resetBtn = document.getElementById("btn-reset");
    if (resetBtn) {
        resetBtn.addEventListener("click", async () => {
            await fetch("/api/game/reset", { method: "POST" });
            localStorage.removeItem(SESSION_KEY);
            window.location.reload();
        });
    }

    document.querySelectorAll(".btn-delete-record").forEach(btn => {
        btn.addEventListener("click", () => {
            const fname = btn.dataset.filename;
            const item = btn.closest(".record-item");
            if (item) item.remove();
            const remaining = document.querySelectorAll(".record-item");
            const countEl = document.querySelector("#content-history p");
            if (remaining.length > 0) {
                if (countEl) countEl.textContent = `共 ${remaining.length} 条记录`;
            } else {
                if (countEl) countEl.remove();
                const historyDiv = document.getElementById("content-history");
                historyDiv.insertAdjacentHTML("beforeend",
                    '<div style="text-align:center;padding:40px;color:#999;">暂无历史对局记录</div>');
            }
            fetch("/api/history/delete", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ filename: fname }),
            }).catch(() => showToast("删除失败", "error"));
        });
    });

    const modalClose = document.getElementById("modal-close");
    if (modalClose) {
        modalClose.addEventListener("click", async () => {
            document.getElementById("result-modal").classList.add("hidden");
            await fetch("/api/game/reset", { method: "POST" });
            localStorage.removeItem(SESSION_KEY);
            window.location.reload();
        });
    }

    const toastUrl = new URLSearchParams(window.location.search).get("toast");
    if (toastUrl) {
        showToast(decodeURIComponent(toastUrl), "error");
        window.history.replaceState({}, "", "/");
    }

    if (document.body.dataset.autoPlay === "true") {
        startPolling();
    }
});

let pollTimer = null;

function startPolling() {
    if (pollTimer) clearTimeout(pollTimer);
    poll();
}

function poll() {
    fetch("/api/game/state")
        .then(r => r.json())
        .then(data => {
            if (!data.game_started) return;

            if (data.board_html) {
                document.getElementById("board-container").innerHTML = data.board_html;
            }

            const p1Status = document.getElementById("p1-status");
            const p2Status = document.getElementById("p2-status");
            if (p1Status) p1Status.innerHTML = data.p1_status_html || "";
            if (p2Status) p2Status.innerHTML = data.p2_status_html || "";

            const p1Raw = document.getElementById("p1-raw");
            if (p1Raw && data.p1_raw_html) p1Raw.innerHTML = data.p1_raw_html;
            const p2Raw = document.getElementById("p2-raw");
            if (p2Raw && data.p2_raw_html) p2Raw.innerHTML = data.p2_raw_html;

            if (data.game_over) {
                document.getElementById("result-modal").classList.remove("hidden");
                document.getElementById("result-title").textContent = data.result_title || "";
                document.getElementById("result-body").textContent = data.result_body || "";
                document.getElementById("result-meta").textContent = data.result_meta || "";
                pollTimer = null;
                return;
            }

            if (data.auto_play) {
                pollTimer = setTimeout(poll, POLL_INTERVAL);
            } else {
                pollTimer = null;
            }
        })
        .catch(err => {
            console.error("Poll error:", err);
            pollTimer = setTimeout(poll, POLL_INTERVAL * 2);
        });
}

function showToast(msg, type) {
    let container = document.getElementById("toast-container");
    if (!container) {
        container = document.createElement("div");
        container.id = "toast-container";
        document.body.appendChild(container);
    }
    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.textContent = msg;
    container.appendChild(toast);
    setTimeout(() => {
        toast.classList.add("toast-fade");
        setTimeout(() => toast.remove(), 400);
    }, 3000);
}
