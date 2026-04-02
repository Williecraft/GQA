// GQA Frontend - 政府表格檢索

const messagesEl = document.getElementById("messages");
const inputEl = document.getElementById("messageInput");
const sendBtn = document.getElementById("sendButton");
const statusBadge = document.getElementById("statusBadge");
const quickActionsEl = document.getElementById("quickActions");
const DEFAULT_TOP_K = 10;

// ── 初始化 ──
document.addEventListener("DOMContentLoaded", () => {
    checkStatus();
    autoResizeInput();
});

// ── 狀態檢查 ──
async function checkStatus() {
    try {
        const res = await fetch("/api/status");
        const data = await res.json();
        if (data.status === "running") {
            statusBadge.textContent = "● 系統就緒";
            statusBadge.classList.add("online");
        } else {
            statusBadge.textContent = "○ 離線";
        }
    } catch {
        statusBadge.textContent = "○ 連線失敗";
    }
}

// ── 快速查詢 ──
function quickQuery(text) {
    inputEl.value = text;
    sendMessage();
}

// ── 鍵盤事件 ──
function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
}

// ── 自動調整輸入框高度 ──
function autoResizeInput() {
    inputEl.addEventListener("input", () => {
        inputEl.style.height = "auto";
        inputEl.style.height = Math.min(inputEl.scrollHeight, 120) + "px";
    });
}

// ── 送出查詢 ──
async function sendMessage() {
    const question = inputEl.value.trim();
    if (!question) return;

    // 隱藏快速查詢
    if (quickActionsEl) quickActionsEl.style.display = "none";

    // 顯示用戶訊息
    appendMessage("user", question);
    inputEl.value = "";
    inputEl.style.height = "auto";

    // 顯示 loading
    const loadingId = appendLoading();

    // 禁用按鈕
    sendBtn.disabled = true;

    try {
        const res = await fetch("/api/query", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question, top_k: DEFAULT_TOP_K }),
        });

        const data = await res.json();
        removeLoading(loadingId);

        if (data.error) {
            appendMessage("bot", `❌ 錯誤：${data.error}`);
        } else if (data.answer) {
            appendRagResponse(data);
        } else {
            appendMessage("bot", "找不到相關的政府表格，請嘗試其他關鍵字。");
        }
    } catch (err) {
        removeLoading(loadingId);
        appendMessage("bot", "❌ 查詢失敗，請確認伺服器是否正常運行。");
    }

    sendBtn.disabled = false;
    scrollToBottom();
}

// ── 新增訊息 ──
function appendMessage(role, text) {
    const div = document.createElement("div");
    div.className = `message ${role === "user" ? "user-message" : "bot-message"}`;

    const avatar = role === "user" ? "👤" : "🤖";

    div.innerHTML = `
        <div class="message-avatar">${avatar}</div>
        <div class="message-content"><p>${escapeHtml(text)}</p></div>
    `;

    messagesEl.appendChild(div);
    scrollToBottom();
}

// ── 顯示表格結果 ──
function appendRagResponse(payload) {
    const div = document.createElement("div");
    div.className = "message bot-message";

    const answer = payload.answer || "目前無法生成回答。";
    const results = payload.tables || [];
    const tablePanel = payload.table_panel || {
        title: "Retrieved Tables",
        summary: `TWIG 取回前 ${results.length} 張相關表格，可展開查看。`,
    };

    let html = `
        <div class="message-avatar">🤖</div>
        <div class="message-content">
            <details class="thinking-step compact-step">
                <summary>
                    <span>${escapeHtml(tablePanel.title || "Retrieved Tables")}</span>
                    <span class="thinking-summary">${escapeHtml(tablePanel.summary || "")}</span>
                </summary>
                <div class="thinking-body compact-body">
                    <p>找到 <strong>${results.length}</strong> 筆相關的政府表格：</p>
    `;

    for (const r of results) {
        const headers = parseHeaders(r.header);
        const rows = r.preview_rows || [];
        const category = r.metadata?.category || "";
        const url = r.metadata?.page_url || "";

        html += `<div class="table-result">`;
        html += `<div class="table-result-header">`;
        html += `<div class="table-result-title">#${r.rank} ${escapeHtml(r.sheet_name)}</div>`;
        html += `<div class="table-result-score">score ${r.score}</div>`;
        html += `</div>`;

        html += `<div class="table-result-meta">`;
        if (category) html += `<span>📂 ${escapeHtml(category)}</span>`;
        if (url) html += `<span><a href="${escapeHtml(url)}" target="_blank" style="color:var(--primary)">🔗 資料來源</a></span>`;
        html += `</div>`;

        if (headers.length > 0) {
            const showCols = Math.min(headers.length, 6);
            html += `<table class="table-preview"><thead><tr>`;
            for (let i = 0; i < showCols; i++) {
                html += `<th>${escapeHtml(headers[i])}</th>`;
            }
            if (headers.length > showCols) html += `<th>...</th>`;
            html += `</tr></thead><tbody>`;

            for (const row of rows.slice(0, 3)) {
                const cells = parseCSVRow(row);
                html += `<tr>`;
                for (let i = 0; i < showCols; i++) {
                    html += `<td>${escapeHtml(cells[i] || "")}</td>`;
                }
                if (headers.length > showCols) html += `<td>...</td>`;
                html += `</tr>`;
            }
            html += `</tbody></table>`;
        }

        html += `</div>`;
    }

    html += `
                </div>
            </details>
            <div class="answer-block answer-block-main">
                <div class="answer-text answer-text-main">${formatText(answer)}</div>
            </div>
        </div>
    `;

    div.innerHTML = html;
    messagesEl.appendChild(div);
    scrollToBottom();
}

// ── Loading 動畫 ──
let loadingCounter = 0;

function appendLoading() {
    const id = `loading-${++loadingCounter}`;
    const div = document.createElement("div");
    div.className = "message bot-message";
    div.id = id;
    div.innerHTML = `
        <div class="message-avatar">🤖</div>
        <div class="message-content">
            <div class="loading-dots"><span></span><span></span><span></span></div>
            <span style="color:var(--text-muted);font-size:0.85rem;margin-left:8px">正在進行檢索與生成...</span>
        </div>
    `;
    messagesEl.appendChild(div);
    scrollToBottom();
    return id;
}

function removeLoading(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

// ── 工具函式 ──
function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text ?? "";
    return div.innerHTML;
}

function formatText(text) {
    return escapeHtml(text).replace(/\n/g, "<br>");
}

function parseHeaders(headerArr) {
    if (!headerArr || headerArr.length === 0) return [];
    // header 格式: ["col1,col2,col3"] (逗號分隔的字串)
    return headerArr[0].split(",").map(h => h.trim());
}

function parseCSVRow(row) {
    // 簡單 CSV 解析
    const result = [];
    let current = "";
    let inQuotes = false;

    for (let i = 0; i < row.length; i++) {
        const ch = row[i];
        if (ch === '"') {
            if (inQuotes && i + 1 < row.length && row[i + 1] === '"') {
                current += '"';
                i++;
            } else {
                inQuotes = !inQuotes;
            }
        } else if (ch === "," && !inQuotes) {
            result.push(current.trim());
            current = "";
        } else {
            current += ch;
        }
    }
    result.push(current.trim());
    return result;
}


