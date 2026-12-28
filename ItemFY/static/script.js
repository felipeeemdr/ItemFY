'use strict';

const renderIcons = () => {
  if (window.lucide && typeof window.lucide.createIcons === 'function') {
    window.lucide.createIcons({ attrs: { 'stroke-width': 1.8 } });
  }
};
window.addEventListener('load', renderIcons);

// Keep both app colors and the matching logo/favicon in sync with the selected theme.
const applyTheme = (theme) => {
  const effective = theme === 'dark' ? 'dark' : 'light';
  document.body.dataset.theme = effective;
  document.body.dataset.effectiveTheme = effective;
  const themeColor = document.querySelector('meta[name="theme-color"]');
  if (themeColor) themeColor.content = effective === 'dark' ? '#101010' : '#F3F0E8';
  const favicon = document.getElementById('itemfy-favicon');
  if (favicon) favicon.href = effective === 'dark'
    ? '/static/assets/favicon-dark.png'
    : '/static/assets/favicon-light.png';
};
applyTheme(document.body.dataset.theme || 'light');

const themeSwitch = document.querySelector('[data-theme-switch]');
if (themeSwitch) {
  const themeInput = document.getElementById('theme-value');
  const themeLabel = document.querySelector('[data-theme-label]');
  const syncThemeSwitch = (theme) => {
    const dark = theme === 'dark';
    themeSwitch.classList.toggle('is-dark', dark);
    themeSwitch.setAttribute('aria-checked', String(dark));
    const title = document.querySelector('.theme-switch-copy strong');
    if (title) title.textContent = `Tema ${dark ? 'escuro' : 'claro'}`;
  };
  syncThemeSwitch(themeInput?.value || document.body.dataset.theme);
  themeSwitch.addEventListener('click', () => {
    const next = (themeInput?.value || document.body.dataset.theme) === 'dark' ? 'light' : 'dark';
    const commitTheme = () => {
      if (themeInput) themeInput.value = next;
      applyTheme(next);
      syncThemeSwitch(next);
    };
    // Crossfade the actual page surfaces. No circular overlay or expanding mask.
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches && document.startViewTransition) {
      const transition = document.startViewTransition(() => {
        document.documentElement.classList.add('theme-transition');
        commitTheme();
      });
      transition.finished.then(() => document.documentElement.classList.remove('theme-transition'), () => document.documentElement.classList.remove('theme-transition'));
    } else {
      document.body.classList.add('theme-color-transition');
      commitTheme();
      window.setTimeout(() => document.body.classList.remove('theme-color-transition'), 460);
    }
  });
}

// Off-canvas navigation is closed by the hamburger, close button, backdrop or Escape.
const sidebar = document.getElementById('app-sidebar');
const backdrop = document.querySelector('.sidebar-backdrop');
const toggleButtons = Array.from(document.querySelectorAll('[data-sidebar-toggle]'));
const closeSidebar = () => {
  if (!sidebar) return;
  sidebar.classList.remove('sidebar-open');
  sidebar.inert = true;
  sidebar.setAttribute('aria-hidden', 'true');
  backdrop?.classList.remove('backdrop-visible');
  document.body.classList.remove('drawer-open');
  toggleButtons.forEach((button) => {
    button.setAttribute('aria-expanded', 'false');
    button.setAttribute('aria-label', 'Abrir menu');
  });
  toggleButtons[0]?.focus({ preventScroll: true });
};
const openSidebar = () => {
  if (!sidebar) return;
  sidebar.inert = false;
  sidebar.setAttribute('aria-hidden', 'false');
  sidebar.classList.add('sidebar-open');
  backdrop?.classList.add('backdrop-visible');
  document.body.classList.add('drawer-open');
  toggleButtons.forEach((button) => {
    button.setAttribute('aria-expanded', 'true');
    button.setAttribute('aria-label', 'Fechar menu');
  });
  sidebar.querySelector('[data-sidebar-close-button]')?.focus({ preventScroll: true });
};
toggleButtons.forEach((button) => button.addEventListener('click', () => {
  sidebar?.classList.contains('sidebar-open') ? closeSidebar() : openSidebar();
}));
document.querySelectorAll('[data-sidebar-close-button]').forEach((button) => button.addEventListener('click', closeSidebar));
backdrop?.addEventListener('click', closeSidebar);
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') {
    closeSidebar();
    if (cropModal && !cropModal.hidden) closeCropper(true);
  }
});
sidebar?.querySelectorAll('a').forEach((link) => link.addEventListener('click', closeSidebar));

// Avoid duplicate submissions and give immediate feedback.
document.addEventListener('submit', (event) => {
  const form = event.target;
  if (!(form instanceof HTMLFormElement) || !form.matches('[data-loading-form]')) return;
  const button = form.querySelector('button[type="submit"]');
  if (!button || button.disabled) return;
  button.dataset.originalHtml = button.innerHTML;
  button.innerHTML = `<span class="button-spinner" aria-hidden="true"></span>${button.dataset.loadingLabel || 'Enviando...'}`;
  button.disabled = true;
  button.setAttribute('aria-busy', 'true');
}, true);

// Preview item photos.
document.querySelectorAll('[data-image-preview]').forEach((input) => {
  input.addEventListener('change', () => {
    const file = input.files && input.files[0];
    const target = document.querySelector('[data-preview-target]');
    if (!target || !file) return;
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      input.value = '';
      target.textContent = 'Formato não aceito. Use JPG, PNG ou WebP.';
      return;
    }
    const url = URL.createObjectURL(file);
    target.innerHTML = '';
    const img = document.createElement('img');
    img.src = url;
    img.alt = 'Prévia do objeto';
    target.appendChild(img);
  });
});

// Square profile-photo cropper: drag to position, zoom, then replace the upload with the crop.
const cropInput = document.querySelector('[data-profile-crop-select]');
const cropModal = document.getElementById('avatar-crop-modal');
const cropStage = document.getElementById('crop-stage');
const cropImage = document.getElementById('crop-source');
const cropZoom = document.getElementById('crop-zoom');
const profilePreview = document.getElementById('profile-photo-preview');
let cropObjectUrl = null;
let cropBaseScale = 1;
let cropOffsetX = 0;
let cropOffsetY = 0;
let cropDragging = false;
let cropPointer = { x: 0, y: 0 };
let cropStartOffset = { x: 0, y: 0 };
const getCropSize = () => cropStage?.clientWidth || 300;

const renderCrop = () => {
  if (!cropImage?.naturalWidth || !cropStage) return;
  const size = getCropSize();
  const zoom = Number(cropZoom?.value || 1);
  const scale = cropBaseScale * zoom;
  const width = cropImage.naturalWidth * scale;
  const height = cropImage.naturalHeight * scale;
  const maxX = Math.max(0, (width - size) / 2);
  const maxY = Math.max(0, (height - size) / 2);
  cropOffsetX = Math.max(-maxX, Math.min(maxX, cropOffsetX));
  cropOffsetY = Math.max(-maxY, Math.min(maxY, cropOffsetY));
  cropImage.style.width = `${width}px`;
  cropImage.style.height = `${height}px`;
  cropImage.style.left = `${(size - width) / 2 + cropOffsetX}px`;
  cropImage.style.top = `${(size - height) / 2 + cropOffsetY}px`;
};
const closeCropper = (clearInput = true) => {
  if (!cropModal) return;
  cropModal.hidden = true;
  cropModal.setAttribute('aria-hidden', 'true');
  if (cropObjectUrl) URL.revokeObjectURL(cropObjectUrl);
  cropObjectUrl = null;
  cropImage?.removeAttribute('src');
  if (clearInput && cropInput) cropInput.value = '';
};
if (cropInput && cropModal && cropImage && cropStage) {
  cropInput.addEventListener('change', () => {
    const file = cropInput.files?.[0];
    if (!file) return;
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 4 * 1024 * 1024) {
      window.alert('Escolha uma imagem JPG, PNG ou WebP de até 4 MB.');
      cropInput.value = '';
      return;
    }
    if (cropObjectUrl) URL.revokeObjectURL(cropObjectUrl);
    cropObjectUrl = URL.createObjectURL(file);
    cropImage.onload = () => {
      cropModal.hidden = false;
      cropModal.setAttribute('aria-hidden', 'false');
      requestAnimationFrame(() => {
        const size = getCropSize();
        cropBaseScale = Math.max(size / cropImage.naturalWidth, size / cropImage.naturalHeight);
        cropOffsetX = 0;
        cropOffsetY = 0;
        if (cropZoom) cropZoom.value = '1';
        renderCrop();
        document.querySelector('[data-crop-apply]')?.focus({ preventScroll: true });
        renderIcons();
      });
    };
    cropImage.src = cropObjectUrl;
  });
  cropZoom?.addEventListener('input', renderCrop);
  cropStage.addEventListener('pointerdown', (event) => {
    cropDragging = true;
    cropPointer = { x: event.clientX, y: event.clientY };
    cropStartOffset = { x: cropOffsetX, y: cropOffsetY };
    cropStage.classList.add('is-dragging');
    cropStage.setPointerCapture(event.pointerId);
  });
  cropStage.addEventListener('pointermove', (event) => {
    if (!cropDragging) return;
    cropOffsetX = cropStartOffset.x + event.clientX - cropPointer.x;
    cropOffsetY = cropStartOffset.y + event.clientY - cropPointer.y;
    renderCrop();
  });
  const stopCropDrag = () => { cropDragging = false; cropStage.classList.remove('is-dragging'); };
  cropStage.addEventListener('pointerup', stopCropDrag);
  cropStage.addEventListener('pointercancel', stopCropDrag);
  document.querySelectorAll('[data-crop-cancel]').forEach((button) => button.addEventListener('click', () => closeCropper(true)));
  document.querySelector('[data-crop-apply]')?.addEventListener('click', () => {
    const scale = cropBaseScale * Number(cropZoom?.value || 1);
    const size = getCropSize();
    const left = (size - cropImage.naturalWidth * scale) / 2 + cropOffsetX;
    const top = (size - cropImage.naturalHeight * scale) / 2 + cropOffsetY;
    const sx = Math.max(0, -left / scale);
    const sy = Math.max(0, -top / scale);
    const sourceSide = size / scale;
    const canvas = document.createElement('canvas');
    canvas.width = 512;
    canvas.height = 512;
    const context = canvas.getContext('2d');
    context.drawImage(cropImage, sx, sy, sourceSide, sourceSide, 0, 0, 512, 512);
    canvas.toBlob((blob) => {
      if (!blob || !cropInput) return;
      const croppedFile = new File([blob], 'foto-perfil.png', { type: 'image/png', lastModified: Date.now() });
      const transfer = new DataTransfer();
      transfer.items.add(croppedFile);
      cropInput.files = transfer.files;
      if (profilePreview) {
        const preview = document.createElement('img');
        preview.src = URL.createObjectURL(blob);
        preview.alt = 'Foto de perfil cortada';
        profilePreview.replaceChildren(preview);
      }
      closeCropper(false);
      const hint = document.querySelector('.profile-editor-info small');
      if (hint) hint.textContent = 'Foto cortada e pronta para salvar.';
    }, 'image/png');
  });
}

// Password helper shows the requirements before the form is submitted.
const passwordInput = document.querySelector('[data-password-input]');
const passwordConfirm = document.querySelector('[data-password-confirm]');
const currentPassword = document.getElementById('senha_atual');
const passwordMatch = document.querySelector('[data-password-match]');
const updatePasswordChecklist = () => {
  if (!passwordInput) return;
  const value = passwordInput.value;
  const checks = {
    length: value.length >= 12 && new TextEncoder().encode(value).length <= 72,
    upper: /[A-Z]/.test(value),
    lower: /[a-z]/.test(value),
    number: /\d/.test(value),
    symbol: /[^A-Za-z0-9]/.test(value),
    different: value.length > 0 && value !== (currentPassword?.value || ''),
  };
  document.querySelectorAll('[data-requirement]').forEach((item) => {
    const valid = checks[item.dataset.requirement];
    item.classList.toggle('is-valid', valid);
    const icon = item.querySelector('i');
    if (icon) icon.setAttribute('data-lucide', valid ? 'check-circle-2' : 'circle');
  });
  if (passwordMatch) {
    const matches = !!passwordConfirm?.value && passwordConfirm.value === value;
    passwordMatch.textContent = !passwordConfirm?.value ? '' : (matches ? 'As senhas coincidem.' : 'As senhas ainda não coincidem.');
    passwordMatch.classList.toggle('is-valid', matches);
  }
  renderIcons();
};
[passwordInput, passwordConfirm, currentPassword].forEach((input) => input?.addEventListener('input', updatePasswordChecklist));

// Quick replies fill the composer; the user reviews and sends them like a normal message.
const chatComposer = document.getElementById('texto');
document.querySelectorAll('[data-quick-reply]').forEach((button) => {
  button.addEventListener('click', () => {
    if (!chatComposer) return;
    chatComposer.value = button.dataset.quickReply || '';
    chatComposer.focus();
    chatComposer.dispatchEvent(new Event('input', { bubbles: true }));
  });
});

// Start the conversation at the latest message.
const messageList = document.getElementById('message-list');
if (messageList) messageList.scrollTop = messageList.scrollHeight;


// Chat attachment label.
const chatAttachmentInput = document.getElementById('chat-attachment');
const chatAttachmentName = document.querySelector('[data-attachment-name]');
chatAttachmentInput?.addEventListener('change', () => {
  const selected = chatAttachmentInput.files?.[0];
  if (!chatAttachmentName) return;
  chatAttachmentName.hidden = !selected;
  chatAttachmentName.textContent = selected ? `Anexo: ${selected.name}` : '';
});
