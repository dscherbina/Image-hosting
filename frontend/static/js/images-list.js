const rowsBody = document.getElementById('rows');
const tableWrap = document.getElementById('table-wrap');
const emptyBox = document.getElementById('empty');
const errorBox = document.getElementById('list-error');
const pagination = document.getElementById('pagination');
const prevButton = document.getElementById('prev');
const nextButton = document.getElementById('next');
const pageInfo = document.getElementById('page-info');

let currentPage = Number(new URLSearchParams(window.location.search).get('page')) || 1;

document.getElementById('upload-tab-btn').addEventListener('click', () => {
    window.location.href = '/upload';
});
document.getElementById('images-tab-btn').addEventListener('click', () => {
    window.location.href = '/images-list';
});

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
        response = await fetch(`/api/images?page=${page}`);
    } catch {
        showError('Не вдалося зʼєднатися із сервером');
        return;
    }
    if (!response.ok) {
        showError(`Помилка ${response.status}`);
        return;
    }

    const data = await response.json();
    currentPage = data.page;
    history.replaceState(null, '', `/images-list?page=${currentPage}`);

    if (data.total === 0) {
        tableWrap.hidden = true;
        pagination.hidden = true;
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

async function deleteImage(id) {
    if (!confirm('Видалити це зображення?')) {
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

prevButton.addEventListener('click', () => load(currentPage - 1));
nextButton.addEventListener('click', () => load(currentPage + 1));

load(currentPage);