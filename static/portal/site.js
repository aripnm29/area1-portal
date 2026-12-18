window.lucide?.createIcons();
const menuToggle = document.querySelector('.menu-toggle');
const nav = document.querySelector('#primary-nav');
menuToggle?.addEventListener('click', () => {
  const open = menuToggle.getAttribute('aria-expanded') === 'true';
  menuToggle.setAttribute('aria-expanded', String(!open));
  menuToggle.setAttribute('aria-label', open ? 'Buka navigasi' : 'Tutup navigasi');
  nav?.classList.toggle('open', !open);
});
nav?.querySelectorAll('a').forEach((link) => link.addEventListener('click', () => {
  nav.classList.remove('open');
  menuToggle?.setAttribute('aria-expanded', 'false');
  menuToggle?.setAttribute('aria-label', 'Buka navigasi');
}));

document.querySelectorAll('form[novalidate]').forEach((form) => {
  form.addEventListener('submit', (event) => {
    const invalid = form.querySelector(':invalid');
    if (invalid) {
      event.preventDefault();
      invalid.setAttribute('aria-invalid', 'true');
      invalid.reportValidity();
      invalid.focus();
    }
  });
  form.querySelectorAll('input, select, textarea').forEach((field) => {
    field.addEventListener('input', () => {
      if (field.checkValidity()) field.removeAttribute('aria-invalid');
    });
  });
});
