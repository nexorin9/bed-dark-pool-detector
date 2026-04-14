/**
 * 床位暗池检测看板 - 前端脚本
 * 调用 /api/dashboard 获取数据，渲染热力图、甘特图、摘要卡片等
 */

// 配置
const API_BASE = '/api';
const REFRESH_INTERVAL = 30; // 秒
let countdownTimer;
let refreshTimer;

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    loadDashboard();
    startAutoRefresh();
});

// 自动刷新
function startAutoRefresh() {
    let remaining = REFRESH_INTERVAL;
    updateCountdown(remaining);

    countdownTimer = setInterval(() => {
        remaining--;
        updateCountdown(remaining);
        if (remaining <= 0) {
            remaining = REFRESH_INTERVAL;
            loadDashboard();
        }
    }, 1000);
}

function updateCountdown(seconds) {
    const el = document.getElementById('countdown');
    if (el) el.textContent = `${seconds}秒后刷新`;
}

function manualRefresh() {
    clearInterval(countdownTimer);
    loadDashboard();
    startAutoRefresh();
}

// 加载看板数据
async function loadDashboard() {
    try {
        const response = await fetch(`${API_BASE}/dashboard`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        renderDashboard(data);
        updateLastTime();
    } catch (error) {
        showError('数据加载失败: ' + error.message);
    }
}

function updateLastTime() {
    const now = new Date();
    const timeStr = now.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
    });
    const el = document.getElementById('lastUpdate');
    if (el) el.textContent = `最后更新: ${timeStr}`;
}

function showError(msg) {
    const containers = [
        'darkPoolTableContainer',
        'heatmapContainer',
        'ganttContainer',
        'recommendationsList'
    ];
    containers.forEach(id => {
        const el = document.getElementById(id);
        if (el) el.innerHTML = `<div class="error-msg">${msg}</div>`;
    });
}

// 渲染看板
function renderDashboard(data) {
    renderSummary(data.dark_pool_summary || {});
    renderDarkPoolTable(data.dark_pool_results || []);
    renderHeatmap(data.heatmap_data || {});
    renderGantt(data.gantt_data || {});
    renderRecommendations(data.recommendations || []);
}

// 渲染摘要卡片
function renderSummary(summary) {
    const totalGapEl = document.getElementById('totalGapBeds');
    const avgScoreEl = document.getElementById('avgScore');
    const anomalyEl = document.getElementById('anomalyCount');
    const severityEl = document.getElementById('severity');
    const severitySubEl = document.getElementById('severitySub');
    const deptCountEl = document.getElementById('deptCount');

    if (totalGapEl) totalGapEl.textContent = summary.total_gap_beds ?? '--';
    if (avgScoreEl) {
        const score = summary.avg_dark_pool_score ?? 0;
        avgScoreEl.textContent = score.toFixed(1);
        avgScoreEl.className = 'card-value ' + getScoreClass(score);
    }
    if (anomalyEl) anomalyEl.textContent = summary.anomaly_dept_count ?? '--';
    if (severityEl) {
        severityEl.textContent = summary.severity ?? '--';
        severityEl.className = 'card-value ' + getSeverityClass(summary.severity);
    }
    if (severitySubEl) severitySubEl.textContent = getSeverityText(summary.severity);
    if (deptCountEl) deptCountEl.textContent = `${summary.total_depts ?? '--'} 个科室`;
}

function getScoreClass(score) {
    if (score < 3) return 'success';
    if (score < 6) return 'warning';
    return 'danger';
}

function getSeverityClass(severity) {
    return 'severity-' + (severity || 'normal');
}

function getSeverityText(severity) {
    const map = {
        'normal': '正常运行',
        'mild': '轻微异常',
        'moderate': '需要关注',
        'severe': '较严重',
        'critical': '紧急处理'
    };
    return map[severity] || '--';
}

// 渲染暗池表格
function renderDarkPoolTable(results) {
    const container = document.getElementById('darkPoolTableContainer');
    if (!container) return;

    if (!results || results.length === 0) {
        container.innerHTML = '<div style="padding:20px;color:#888;text-align:center">暂无数据</div>';
        return;
    }

    let html = `
        <table class="dark-pool-table">
            <thead>
                <tr>
                    <th>科室</th>
                    <th>总床位</th>
                    <th>名义可用</th>
                    <th>实际可用</th>
                    <th>暗池深度</th>
                    <th>评分</th>
                    <th>状态</th>
                </tr>
            </thead>
            <tbody>
    `;

    results.forEach(r => {
        const score = r.dark_pool_score ?? 0;
        const scoreClass = score < 3 ? 'score-low' : (score < 6 ? 'score-medium' : 'score-high');
        const gap = r.gap_beds ?? (r.nominal_available - r.actual_available);

        html += `
            <tr>
                <td><strong>${r.dept}</strong></td>
                <td>${r.total ?? '--'}</td>
                <td>${r.nominal_available ?? '--'}</td>
                <td>${r.actual_available ?? '--'}</td>
                <td style="color:#d32f2f;font-weight:600">${gap}</td>
                <td><span class="score-badge ${scoreClass}">${score.toFixed(1)}</span></td>
                <td>${r.anomaly_flag ? '<span class="anomaly-badge">异常</span>' : '<span style="color:#2e7d32">正常</span>'}</td>
            </tr>
        `;
    });

    html += '</tbody></table>';
    container.innerHTML = html;
}

// 渲染热力图
function renderHeatmap(heatmapData) {
    const container = document.getElementById('heatmapContainer');
    if (!container) return;

    if (!heatmapData || !heatmapData.cells || heatmapData.cells.length === 0) {
        container.innerHTML = '<div style="padding:20px;color:#888;text-align:center">暂无热力图数据</div>';
        return;
    }

    const { departments, time_slots, cells } = heatmapData;

    // 构建热力图矩阵
    const matrix = {};
    cells.forEach(cell => {
        if (!matrix[cell.dept]) matrix[cell.dept] = {};
        matrix[cell.dept][cell.hour_offset ?? cell.day_offset] = cell;
    });

    // 限制显示的时段数量（避免太宽）
    const maxSlots = 12;
    const displaySlots = time_slots.slice(0, maxSlots);
    const slotStep = Math.max(1, Math.floor(time_slots.length / maxSlots));

    let html = `
        <table class="heatmap-table">
            <thead>
                <tr>
                    <th>科室</th>
    `;

    displaySlots.forEach((slot, i) => {
        html += `<th>${slot.label}</th>`;
    });

    html += '</tr></thead><tbody>';

    departments.forEach(dept => {
        html += `<tr><td><strong>${dept}</strong></td>`;
        displaySlots.forEach((slot, i) => {
            const actualIdx = i * slotStep;
            const cell = matrix[dept]?.[actualIdx];
            if (cell) {
                const rate = cell.availability_rate ?? 0;
                const colorClass = getHeatmapColorClass(rate);
                html += `<td><div class="heatmap-cell ${colorClass}">${(rate * 100).toFixed(0)}%</div></td>`;
            } else {
                html += '<td><div class="heatmap-cell">--</div></td>';
            }
        });
        html += '</tr>';
    });

    html += '</tbody></table>';
    container.innerHTML = html;
}

function getHeatmapColorClass(rate) {
    if (rate >= 0.7) return 'heatmap-green';
    if (rate >= 0.4) return 'heatmap-yellow';
    if (rate >= 0.2) return 'heatmap-orange';
    return 'heatmap-red';
}

// 渲染甘特图
function renderGantt(ganttData) {
    const container = document.getElementById('ganttContainer');
    const deptCountEl = document.getElementById('ganttDeptCount');
    if (!container) return;

    if (!ganttData || !ganttData.events || ganttData.events.length === 0) {
        container.innerHTML = '<div style="padding:20px;color:#888;text-align:center">暂无甘特图数据</div>';
        return;
    }

    const { events, departments, time_range } = ganttData;

    if (deptCountEl) deptCountEl.textContent = `${(departments || []).length} 个科室`;

    // 解析时间范围
    const startTime = new Date(time_range?.start || Date.now());
    const endTime = new Date(time_range?.end || startTime.getTime() + 72 * 3600000);
    const totalMs = endTime.getTime() - startTime.getTime();

    // 按科室分组显示
    const deptEvents = {};
    events.forEach(e => {
        if (!deptEvents[e.dept]) deptEvents[e.dept] = [];
        deptEvents[e.dept].push(e);
    });

    let html = '';
    const displayDepts = (departments || Object.keys(deptEvents)).slice(0, 15);

    displayDepts.forEach(dept => {
        html += `
            <div class="gantt-row">
                <div class="gantt-label">${dept}</div>
                <div class="gantt-bar-container">
        `;

        const deptEvts = deptEvents[dept] || [];
        deptEvts.forEach(evt => {
            const evtStart = new Date(evt.start);
            const evtEnd = new Date(evt.end);

            const leftPct = Math.max(0, ((evtStart.getTime() - startTime.getTime()) / totalMs) * 100);
            const widthPct = Math.min(100 - leftPct, ((evtEnd.getTime() - evtStart.getTime()) / totalMs) * 100);

            if (widthPct > 0.5) {
                const barType = evt.type || 'occupied';
                html += `
                    <div class="gantt-bar ${barType}"
                         style="left:${leftPct}%;width:${widthPct}%"
                         title="${evt.label || ''}">
                        ${widthPct > 8 ? (evt.label || '') : ''}
                    </div>
                `;
            }
        });

        html += '</div></div>';
    });

    container.innerHTML = html || '<div style="padding:20px;color:#888;text-align:center">暂无数据</div>';
}

// 渲染建议
function renderRecommendations(recommendations) {
    const container = document.getElementById('recommendationsList');
    const countEl = document.getElementById('recommendCount');
    if (!container) return;

    if (countEl) countEl.textContent = `${recommendations.length} 条建议`;

    if (!recommendations || recommendations.length === 0) {
        container.innerHTML = '<div style="padding:20px;color:#888;text-align:center">暂无建议</div>';
        return;
    }

    let html = '';
    recommendations.slice(0, 10).forEach(rec => {
        const priority = rec.priority ?? 99;
        const priorityClass = priority <= 1 ? 'priority-1' : (priority <= 2 ? 'priority-2' : (priority <= 3 ? 'priority-3' : 'priority-other'));

        html += `
            <div class="recommend-item">
                <div class="recommend-priority ${priorityClass}">${priority}</div>
                <div class="recommend-info">
                    <div class="recommend-dept">${rec.dept}</div>
                    <div class="recommend-beds">实际可用: ${rec.actual_available} 床</div>
                    <div class="recommend-reason">${rec.reason || ''}</div>
                </div>
            </div>
        `;
    });

    container.innerHTML = html;
}