let activePicker;
let pendingFrame;

export function fitPickerPopup(trigger, popup) {
  activePicker = { trigger, popup };
  const viewport = window.visualViewport;
  const frame = trigger.closest('dialog')?.getBoundingClientRect();
  const viewportLeft = viewport?.offsetLeft ?? 0;
  const viewportTop = viewport?.offsetTop ?? 0;
  const viewportRight = viewportLeft + (viewport?.width ?? document.documentElement.clientWidth);
  const viewportBottom = viewportTop + (viewport?.height ?? document.documentElement.clientHeight);
  const left = Math.max(viewportLeft, frame?.left ?? viewportLeft) + 8;
  const right = Math.min(viewportRight, frame?.right ?? viewportRight) - 8;
  const top = Math.max(viewportTop, frame?.top ?? viewportTop) + 8;
  const bottom = Math.min(viewportBottom, frame?.bottom ?? viewportBottom) - 8;
  const anchor = trigger.getBoundingClientRect();
  const previousScroll = popup.scrollTop;

  popup.style.left = '0px';
  popup.style.top = '0px';
  const maxWidth = `${Math.max(1, right - left)}px`;
  popup.style.setProperty('--picker-fit-width', maxWidth);
  popup.style.maxWidth = maxWidth;
  popup.style.maxHeight = '';
  const origin = popup.getBoundingClientRect();
  const spaceBefore = Math.max(0, anchor.top - top - 6);
  const spaceAfter = Math.max(0, bottom - anchor.bottom - 6);
  const opensAbove = origin.height > spaceAfter && spaceBefore > spaceAfter;
  const preferredSpace = opensAbove ? spaceBefore : spaceAfter;
  // On a very short screen, let the picker overlap its trigger and scroll inside.
  const availableHeight = preferredSpace < Math.min(origin.height, 128)
    ? bottom - top
    : preferredSpace;
  popup.style.maxHeight = `${Math.max(1, Math.min(origin.height, availableHeight))}px`;
  const height = popup.getBoundingClientRect().height;
  const x = Math.max(left, Math.min(anchor.left, right - origin.width));
  const preferredY = opensAbove ? anchor.top - height - 6 : anchor.bottom + 6;
  const y = Math.max(top, Math.min(preferredY, bottom - height));
  popup.style.left = `${x - origin.left}px`;
  popup.style.top = `${y - origin.top}px`;
  popup.scrollTop = previousScroll;
}

function refitPicker(event) {
  if (!activePicker || (event.target instanceof Node && activePicker.popup.contains(event.target)) || pendingFrame) return;
  pendingFrame = requestAnimationFrame(() => {
    pendingFrame = null;
    const picker = activePicker;
    if (picker?.popup.getClientRects().length) fitPickerPopup(picker.trigger, picker.popup);
    else activePicker = null;
  });
}

window.addEventListener('resize', refitPicker);
window.addEventListener('scroll', refitPicker, { capture: true, passive: true });
window.visualViewport?.addEventListener('resize', refitPicker);
window.visualViewport?.addEventListener('scroll', refitPicker);
