const FIELDS = [
    { key: 'pub',    label: 'Публикации' },
    { key: 'cit',    label: 'Цитирования' },
    { key: 'grants', label: 'Гранты, млн ₽' },
    { key: 'def',    label: 'Защиты диссертаций' },
    { key: 'pat',    label: 'Патенты' }
];
const COLORS = ['#FFD600', '#222222', '#E53935', '#9e9e9e'];

const state = { year: YEARS[YEARS.length - 1], dept: 'all', sortKey: 'pub', sortDir: -1 };
const $ = id => document.getElementById(id);
let lineChart, barChart, pieChart;

const yearIdx = () => state.year === 'all' ? YEARS.map((_, i) => i) : [YEARS.indexOf(+state.year)];
const employees = () => EMPLOYEES.filter(e => state.dept === 'all' || e.dept === +state.dept);
const sumEmp = (e, key, ix) => ix.reduce((s, i) => s + e[key][i], 0);
const total = (list, key, ix) => Math.round(list.reduce((s, e) => s + sumEmp(e, key, ix), 0) * 10) / 10;
const fmt = n => Number.isInteger(n) ? n.toLocaleString('ru-RU') : n.toFixed(1).replace('.', ',');

function initFilters() {
    $('year').innerHTML = '<option value="all">Все годы</option>' +
        YEARS.map(y => `<option value="${y}">${y}</option>`).join('');
    $('year').value = state.year;
    $('dept').innerHTML = '<option value="all">Все подразделения</option>' +
        DEPARTMENTS.map((d, i) => `<option value="${i}">${d}</option>`).join('');
    $('year').onchange = e => { state.year = e.target.value; render(); };
    $('dept').onchange = e => { state.dept = e.target.value; render(); };
}

function renderCards() {
    const list = employees(), ix = yearIdx();
    $('cards').innerHTML = FIELDS.map(f => {
        const val = total(list, f.key, ix);
        let delta = '<div class="card-delta">за весь период</div>';
        if (state.year !== 'all' && ix[0] > 0) {
            const diff = Math.round((val - total(list, f.key, [ix[0] - 1])) * 10) / 10;
            const prev = YEARS[ix[0] - 1];
            if (diff > 0) delta = `<div class="card-delta up">▲ +${fmt(diff)} к ${prev}</div>`;
            else if (diff < 0) delta = `<div class="card-delta down">▼ ${fmt(diff)} к ${prev}</div>`;
            else delta = `<div class="card-delta">без изменений к ${prev}</div>`;
        } else if (state.year !== 'all') {
            delta = '<div class="card-delta">первый год наблюдений</div>';
        }
        return `<div class="card"><div class="card-label">${f.label}</div>
                <div class="card-value">${fmt(val)}</div>${delta}</div>`;
    }).join('');
}

function deptTotals(key) {
    const ix = yearIdx();
    return DEPARTMENTS.map((_, d) => total(EMPLOYEES.filter(e => e.dept === d), key, ix));
}

function renderCharts() {
    Chart.defaults.font.family = 'Arial, sans-serif';
    const pubs = YEARS.map((_, i) => total(employees(), 'pub', [i]));
    const selected = i => state.dept === 'all' || i === +state.dept;

    if (!lineChart) {
        lineChart = new Chart($('lineChart'), {
            type: 'line',
            data: { labels: YEARS, datasets: [{ label: 'Публикации', data: pubs,
                borderColor: '#222', backgroundColor: '#FFD600', pointRadius: 6, tension: 0.25 }] },
            options: { maintainAspectRatio: false, plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true } } }
        });
        barChart = new Chart($('barChart'), {
            type: 'bar',
            data: { labels: DEPARTMENTS, datasets: [{ label: 'Цитирования', data: [] , borderColor: '#222', borderWidth: 1 }] },
            options: { maintainAspectRatio: false, plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true } } }
        });
        pieChart = new Chart($('pieChart'), {
            type: 'doughnut',
            data: { labels: DEPARTMENTS, datasets: [{ data: [], backgroundColor: COLORS, borderColor: '#fff' }] },
            options: { maintainAspectRatio: false, plugins: { legend: { position: 'bottom' } } }
        });
    }
    lineChart.data.datasets[0].data = pubs;
    barChart.data.datasets[0].data = deptTotals('cit');
    barChart.data.datasets[0].backgroundColor = DEPARTMENTS.map((_, i) => selected(i) ? '#FFD600' : '#e0e0e0');
    pieChart.data.datasets[0].data = deptTotals('grants');
    lineChart.update(); barChart.update(); pieChart.update();
}

function renderTable() {
    const ix = yearIdx();
    const rows = employees().map(e => ({
        name: e.name, dept: DEPARTMENTS[e.dept],
        pub: sumEmp(e, 'pub', ix), cit: sumEmp(e, 'cit', ix),
        grants: Math.round(sumEmp(e, 'grants', ix) * 10) / 10,
        def: sumEmp(e, 'def', ix), pat: sumEmp(e, 'pat', ix)
    }));
    const k = state.sortKey, dir = state.sortDir;
    rows.sort((a, b) => (typeof a[k] === 'string' ? a[k].localeCompare(b[k], 'ru') : a[k] - b[k]) * dir);

    document.querySelector('#table tbody').innerHTML = rows.map(r =>
        `<tr><td>${r.name}</td><td>${r.dept}</td><td class="num">${fmt(r.pub)}</td>
         <td class="num">${fmt(r.cit)}</td><td class="num">${fmt(r.grants)}</td>
         <td class="num">${fmt(r.def)}</td><td class="num">${fmt(r.pat)}</td></tr>`).join('');

    document.querySelectorAll('#table th').forEach(th =>
        th.classList.toggle('sorted', th.dataset.key === k));
}

function initSort() {
    document.querySelectorAll('#table th').forEach(th => {
        th.onclick = () => {
            const key = th.dataset.key;
            state.sortDir = state.sortKey === key ? -state.sortDir : (key === 'name' || key === 'dept' ? 1 : -1);
            state.sortKey = key;
            renderTable();
        };
    });
}

function render() { renderCards(); renderCharts(); renderTable(); }

async function start() {
    try {
        const r = await fetch('/api/kpi');
        if (r.ok) {
            const d = await r.json();
            YEARS = d.years; DEPARTMENTS = d.departments; EMPLOYEES = d.employees;
        }
    } catch (e) {}
    state.year = YEARS[YEARS.length - 1];
    initFilters();
    initSort();
    render();
}
start();
