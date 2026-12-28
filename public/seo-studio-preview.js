(() => {
  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.sc-sticky-cta-close').forEach((button) => {
      button.addEventListener('click', () => button.closest('.sc-sticky-cta')?.remove());
    });
  });
})();
