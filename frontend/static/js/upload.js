const fileInput = document.getElementById('file-upload');
const dropzone = document.querySelector('.upload__dropzone');
const linkInput = document.querySelector('.upload__input');
const copyButton = document.querySelector('.upload__copy');
const errorBox = document.getElementById('upload-error');

document.getElementById('upload-tab-btn').addEventListener('click', () => {
    window.location.href = '/upload';
});
document.getElementById('images-tab-btn').addEventListener('click', () => {
    window.location.href = '/images-list';
});

function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
}

async function uploadFile(file) {
    errorBox.hidden = true;
    const formData = new FormData();
    formData.append('file', file);

    let response;
    try {
        response = await fetch('/api/upload', { method: 'POST', body: formData });
    } catch {
        showError('Не вдалося зʼєднатися із сервером');
        return;
    }

    const data = await response.json().catch(() => ({
        error: response.status === 413 ? 'Файл завеликий, максимум 5 МБ' : `Помилка ${response.status}`,
    }));

    if (!response.ok) {
        showError(data.error);
        return;
    }
    linkInput.value = new URL(data.url, window.location.href).href;
}

fileInput.addEventListener('change', () => {
    if (fileInput.files.length) {
        uploadFile(fileInput.files[0]);
    }
    fileInput.value = '';
});

['dragenter', 'dragover', 'dragleave', 'drop'].forEach((eventName) => {
    dropzone.addEventListener(eventName, (event) => {
        event.preventDefault();
        event.stopPropagation();
    });
});

dropzone.addEventListener('drop', (event) => {
    if (event.dataTransfer.files.length) {
        uploadFile(event.dataTransfer.files[0]);
    }
});

copyButton.addEventListener('click', async () => {
    if (!linkInput.value) {
        return;
    }
    await navigator.clipboard.writeText(linkInput.value);
    copyButton.textContent = 'COPIED!';
    setTimeout(() => {
        copyButton.textContent = 'COPY';
    }, 2000);
});