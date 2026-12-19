// The workspace radio remains the single source of truth across Streamlit reruns.
(() => {
  const host = window.frameElement?.hasAttribute("srcdoc") ? window.parent : window;
  const main = host.document.querySelector('[data-testid="stMain"]');
  if (!main) return;

  const previous = main.editorialNavigation;
  previous?.controller.abort();

  const controller = new host.AbortController();
  const state = main.editorialNavigation = {
    controller, until: previous?.until || 0, last: previous?.last || 0
  };
  const signal = controller.signal;
  const reduced = host.matchMedia("(prefers-reduced-motion: reduce)");
  const panel = index => main.querySelector(".st-key-section_" + index);
  const choices = () => [...main.querySelectorAll('.st-key-landing_tab input[type="radio"]')];
  const excluded = target => {
    const text = target.closest("textarea");
    return (text && text.scrollHeight > text.clientHeight + 1) ||
      target.closest('select, [role="listbox"], [contenteditable="true"]') ||
      main.querySelector(".st-key-tutorial")?.offsetHeight;
  };
  const edge = direction => direction > 0
    ? main.scrollHeight - main.clientHeight - main.scrollTop <= 2
    : main.scrollTop <= 2;

  main.addEventListener("change", event => {
    if (event.target.closest(".st-key-landing_tab")) main.scrollTop = 0;
  }, {signal});
  main.addEventListener("click", event => {
    const button = event.target.closest('[class*="st-key-page_links_"] button');
    if (!button) return;
    event.preventDefault();
    event.stopPropagation();
    advance(button.textContent.trim().startsWith("↑") ? -1 : 1);
  }, {signal, capture:true});

  function advance(direction) {
    const index = choices().findIndex(option => option.checked);
    const option = choices()[index + direction];
    const current = panel(index);
    if (!option || !current || !choices()[index]?.checked) return;
    state.until = Date.now() + 740;
    const switchPage = () => {
      if (signal.aborted || !choices()[index]?.checked) return;
      option.click();
      current.getAnimations().forEach(a => a.cancel());
      main.scrollTop = 0;
    };
    if (reduced.matches) return switchPage();
    main.style.setProperty("--entry-y", direction * 16 + "px");
    const motion = current.animate([
      {transform:"none", opacity:1},
      {transform:"perspective(1200px) translateZ(-32px) translateY(" + (-direction * 14) + "px)", opacity:.12}
    ], {duration:260, easing:"cubic-bezier(.42,0,.7,1)", fill:"forwards"});
    motion.onfinish = switchPage;
    signal.addEventListener("abort", () => motion.cancel(), {once:true});
    // Restore the current page if a server connection drops mid-transition.
    host.setTimeout(() => motion.cancel(), 2500);
  }

  // Treat trackpad momentum as part of the same gesture, including across reruns.
  let distance = 0, paging = false;
  main.addEventListener("wheel", event => {
    if (event.ctrlKey || event.shiftKey || Math.abs(event.deltaX) >= Math.abs(event.deltaY)
        || excluded(event.target) || event.defaultPrevented) return;
    const now = Date.now(), direction = Math.sign(event.deltaY);
    if (now - state.last > 160) {
      distance = 0;
      paging = edge(direction);
    }
    state.last = now;
    if (now < state.until) {
      event.preventDefault();
      state.until = Math.max(state.until, now + 170);
      return;
    }
    if (!paging || !edge(direction)) return;
    event.preventDefault();
    distance += event.deltaY * (event.deltaMode ? 40 : 1);
    if (Math.abs(distance) >= 18) {
      paging = false;
      advance(direction);
    }
  }, {signal, passive:false});

  let swipe;
  main.addEventListener("touchstart", event => {
    swipe = null;
    if (event.touches.length !== 1 || excluded(event.target)) return;
    const {clientX:x, clientY:y} = event.touches[0];
    swipe = {x, y, top:edge(-1), bottom:edge(1)};
  }, {signal, passive:true});
  main.addEventListener("touchend", event => {
    if (!swipe || event.touches.length || Date.now() < state.until) return;
    const touch = event.changedTouches[0], dy = swipe.y - touch.clientY;
    if (Math.abs(dy) > Math.max(44, Math.abs(swipe.x - touch.clientX)) &&
        (dy > 0 ? swipe.bottom : swipe.top)) advance(Math.sign(dy));
    swipe = null;
  }, {signal, passive:true});
})();
