export default function({parentElement, data}) {
  const canvas = parentElement.querySelector('.map-canvas');
  const parsed = new DOMParser().parseFromString(data.svg, 'image/svg+xml');
  const svg = document.importNode(parsed.documentElement, true);
  canvas.replaceChildren(svg);
  const b = svg.viewBox.baseVal;
  const initial = {x:b.x, y:b.y, width:b.width, height:b.height};
  let view = {...initial};
  let drag = null;
  const output = parentElement.querySelector('output');
  function draw() {
    svg.setAttribute('viewBox', `${view.x} ${view.y} ${view.width} ${view.height}`);
    output.textContent = `${Math.round(initial.width / view.width * 100)}%`;
  }
  function world(event) {
    const point = svg.createSVGPoint();
    point.x = event.clientX; point.y = event.clientY;
    return point.matrixTransform(svg.getScreenCTM().inverse());
  }
  function zoom(factor, anchor = {x:view.x + view.width/2, y:view.y + view.height/2}) {
    const next = view.width / factor;
    if (next < initial.width/12 || next > initial.width*2) return;
    view.x = anchor.x - (anchor.x-view.x)/factor;
    view.y = anchor.y - (anchor.y-view.y)/factor;
    view.width /= factor; view.height /= factor;
    draw();
  }
  function pointerdown(event) {
    if (event.button !== 0 || !event.isPrimary) return;
    drag = {point:world(event), id:event.pointerId};
    canvas.setPointerCapture(event.pointerId);
    canvas.classList.add('dragging');
    canvas.focus({preventScroll:true});
  }
  function pointermove(event) {
    if (!drag || drag.id !== event.pointerId) return;
    const current = world(event);
    view.x += drag.point.x-current.x;
    view.y += drag.point.y-current.y;
    draw();
  }
  function stop(event) {
    if (!drag || drag.id !== event.pointerId) return;
    drag = null;
    canvas.classList.remove('dragging');
  }
  function wheel(event) {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    zoom(event.deltaY < 0 ? 1.15 : 1/1.15, world(event));
  }
  function keydown(event) {
    const distance = view.width * .04;
    switch(event.key) {
      case '+': case '=': zoom(1.25); break;
      case '-': zoom(.8); break;
      case 'Home': view = {...initial}; draw(); break;
      case 'ArrowLeft': view.x -= distance; draw(); break;
      case 'ArrowRight': view.x += distance; draw(); break;
      case 'ArrowUp': view.y -= distance; draw(); break;
      case 'ArrowDown': view.y += distance; draw(); break;
      default: return;
    }
    event.preventDefault();
  }
  const handlers = {in:()=>zoom(1.25), out:()=>zoom(.8), fit:()=>{view={...initial};draw();}};
  const buttons = [...parentElement.querySelectorAll('button[data-action]')];
  buttons.forEach(button=>button.onclick=handlers[button.dataset.action]);
  canvas.addEventListener('pointerdown',pointerdown);
  canvas.addEventListener('pointermove',pointermove);
  canvas.addEventListener('pointerup',stop);
  canvas.addEventListener('pointercancel',stop);
  canvas.addEventListener('lostpointercapture',stop);
  canvas.addEventListener('wheel',wheel,{passive:false});
  canvas.addEventListener('keydown',keydown);
  draw();
  return ()=>{
    canvas.removeEventListener('pointerdown',pointerdown);
    canvas.removeEventListener('pointermove',pointermove);
    canvas.removeEventListener('pointerup',stop);
    canvas.removeEventListener('pointercancel',stop);
    canvas.removeEventListener('lostpointercapture',stop);
    canvas.removeEventListener('wheel',wheel);
    canvas.removeEventListener('keydown',keydown);
    buttons.forEach(button=>button.onclick=null);
  };
}
