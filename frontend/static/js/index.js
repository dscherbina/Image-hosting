const blocks = document.querySelectorAll('.hero__img');
blocks[Math.floor(Math.random() * blocks.length)].classList.add('is-visible');

document.body.style.backgroundColor = '#151515';

document.querySelector('.header__button-btn').addEventListener('click', () => {
    window.location.href = '/upload';
});