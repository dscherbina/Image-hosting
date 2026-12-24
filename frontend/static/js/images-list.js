const rowsBody = document.getElementById('rows');
const tableWrap = document.getElementById('table-wrap');
const emptyBox = document.getElementById('empty');
const errorBox = document.getElementById('list-error');
const pagination = document.getElementById('pagination');
const prevButton = document.getElementById('prev');
const nextButton = document.getElementById('next');
const pageInfo = document.getElementById('page-info');

const form = document.getElementById('filters');
const searchInput = document.getElementById('filter-search');
const typeSelect = document.getElementById('filter-type');
const fromInput = document.getElementById('filter-from');
const toInput = document.getElementById('filter-to');

const urlParams = new URLSearchParams(window.location.search);
let currentPage = Number(urlParams.get('page')) || 1;
let currentFilters = {
    search: urlParams.get('search') || '',
    file_type: urlParams.get('file_type') || '',
    date_from: urlParams.get('date_from') || '',
    date_to: urlParams.get('date_to') || '',
};

searchInput.value = currentFilters.search;
typeSelect.value = currentFilters.file_type;
fromInput.value = currentFilters.date_from;
toInput.value = currentFilters.date_to;

document.getElementById('upload-tab-btn').addEventListener('click', () => {
    window.location.href = '/upload';
});
document.getElementById('images-tab-btn').addEventListener('click', () => {
    window.location.href = '/images-list';
});

function hasFilters() {
    return Object.values(currentFilters).some(Boolean);
}

function queryString(page) {
    const query = new URLSearchParams();
    query.set('page', page);
    for (const [key, value] of Object.entries(currentFilters)) {
        if (value) {
            query.set(key, value);
        }
    }
    return query.toString();
}

function cell(text) {
    const td = document.createElement('td');
    td.textContent = text;
    return td;
}

function buildRow(image) {
    const row = document.createElement('tr');

    const fileCell = document.createElement('td');
    const link = document.createElement('a');
    link.href = image.url;
    link.target = '_blank';
    link.className = 'images__link';
    link.textContent = image.filename;
    link.addEventListener('click', () => registerView(image.id));
    fileCell.appendChild(link);

    const actionCell = document.createElement('td');
    const button = document.createElement('button');
    button.className = 'images__delete';
    button.textContent = 'Видалити';
    button.addEventListener('click', () => deleteImage(image.id));
    actionCell.appendChild(button);

    row.append(
        fileCell,
        cell(image.original_name),
        cell(image.size_kb),
        cell(image.upload_time),
        cell(image.file_type),
        cell(image.views),
        actionCell,
    );
    return row;
}

function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
}

async function load(page) {
    errorBox.hidden = true;

    let response;
    try {
        response = await fetch(`/api/images?${queryString(page)}`);
    } catch {
        showError('Не вдалося зʼєднатися із сервером');
        return;
    }
    if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        showError(data.error || `Помилка ${response.status}`);
        return;
    }

    const data = await response.json();
    currentPage = data.page;
    history.replaceState(null, '', `/images-list?${queryString(currentPage)}`);

    if (data.total === 0) {
        tableWrap.hidden = true;
        pagination.hidden = true;
        emptyBox.textContent = hasFilters()
            ? 'Нічого не знайдено за вказаними фільтрами'
            : 'Немає завантажених зображень';
        emptyBox.hidden = false;
        return;
    }

    emptyBox.hidden = true;
    tableWrap.hidden = false;
    pagination.hidden = false;
    rowsBody.replaceChildren(...data.items.map(buildRow));
    pageInfo.textContent = `Сторінка ${data.page} з ${data.pages}`;
    prevButton.disabled = data.page <= 1;
    nextButton.disabled = data.page >= data.pages;
}

async function registerView(id) {
    try {
        await fetch(`/api/images/${id}`);
    } catch {
        return;
    }
    load(currentPage);
}

async function deleteImage(id) {
    if (!confirm('Перемістити це зображення до кошика?')) {
        return;
    }
    const response = await fetch(`/api/images/${id}`, { method: 'DELETE' });
    if (!response.ok) {
        const data = await response.json().catch(() => ({ error: `Помилка ${response.status}` }));
        showError(data.error);
        return;
    }
    load(currentPage);
}

form.addEventListener('submit', (event) => {
    event.preventDefault();
    if (fromInput.value && toInput.value && fromInput.value > toInput.value) {
        showError('Дата «від» пізніша за дату «до»');
        return;
    }
    currentFilters = {
        search: searchInput.value.trim(),
        file_type: typeSelect.value,
        date_from: fromInput.value,
        date_to: toInput.value,
    };
    load(1);
});

document.getElementById('filter-reset').addEventListener('click', () => {
    form.reset();
    currentFilters = { search: '', file_type: '', date_from: '', date_to: '' };
    load(1);
});

prevButton.addEventListener('click', () => load(currentPage - 1));
nextButton.addEventListener('click', () => load(currentPage + 1));

load(currentPage);