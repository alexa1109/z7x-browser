(function () {
  'use strict';
  if (window.__lanternTvFocusV1) return;
  var enabled = false, focused = null, cached = [], cachedAt = 0, styled = [];
  var semanticSelector = 'a[href],area[href],button,input:not([type="hidden"]),select,textarea,label[for],summary,' +
    '[role="button"],[role="link"],[role="checkbox"],[role="radio"],[role="tab"],' +
    '[role="menuitem"],[role="menuitemcheckbox"],[role="menuitemradio"],[role="option"],' +
    '[role="switch"],[role="slider"],[role="combobox"],[role="treeitem"],' +
    '[contenteditable]:not([contenteditable="false"]),[onclick],[data-action],video[controls],audio[controls]';
  function owner(e) { return e.ownerDocument.defaultView; }
  function parent(e) {
    if (e.parentElement) return e.parentElement;
    var root = e.getRootNode ? e.getRootNode() : null;
    if (root && root.host) return root.host;
    try { return owner(e).frameElement; } catch (ignored) { return null; }
  }
  function contains(outer, inner) {
    for (var n = inner, i = 0; n && i < 80; n = parent(n), i++) if (n === outer) return true;
    return false;
  }
  function viewport() {
    var v = window.visualViewport;
    return {left: v ? v.offsetLeft : 0, top: v ? v.offsetTop : 0,
      width: v ? v.width : innerWidth, height: v ? v.height : innerHeight};
  }
  function rect(e) {
    var r = e.getBoundingClientRect(), w = owner(e);
    var result = {left:r.left, top:r.top, right:r.right, bottom:r.bottom, width:r.width, height:r.height};
    for (var i = 0; w !== window && i < 8; i++) {
      var frame; try { frame = w.frameElement; } catch (ignored) { break; }
      if (!frame) break;
      var f = frame.getBoundingClientRect(), sx = f.width / (frame.offsetWidth || f.width || 1);
      var sy = f.height / (frame.offsetHeight || f.height || 1);
      result.left = f.left + (frame.clientLeft + result.left) * sx;
      result.right = f.left + (frame.clientLeft + result.right) * sx;
      result.top = f.top + (frame.clientTop + result.top) * sy;
      result.bottom = f.top + (frame.clientTop + result.bottom) * sy;
      result.width *= sx; result.height *= sy; w = owner(frame);
    }
    return result;
  }
  function valid(e) {
    if (!e || !e.ownerDocument || !e.getBoundingClientRect || e.disabled || e.getAttribute('aria-disabled') === 'true') return false;
    var r = e.getBoundingClientRect(), css = owner(e).getComputedStyle(e);
    if (r.width < 3 || r.height < 3 || css.visibility !== 'visible' || css.display === 'none' || css.pointerEvents === 'none') return false;
    for (var n = e, i = 0; n && i < 80; n = parent(n), i++) {
      if (n.hidden || n.getAttribute('aria-hidden') === 'true' || n.hasAttribute('inert')) return false;
      var s = owner(n).getComputedStyle(n);
      if (s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity) === 0) return false;
    }
    return e.isConnected === undefined || e.isConnected;
  }
  function clipped(e) {
    var r = rect(e), v = viewport();
    var box = {left:Math.max(r.left,v.left),top:Math.max(r.top,v.top),
      right:Math.min(r.right,v.left+v.width),bottom:Math.min(r.bottom,v.top+v.height)};
    for (var p = parent(e), i = 0; p && i < 80; p = parent(p), i++) {
      var css = owner(p).getComputedStyle(p), pr = rect(p);
      if (p.tagName === 'IFRAME' || /(hidden|auto|scroll|clip)/.test(css.overflowX)) {
        box.left = Math.max(box.left,pr.left); box.right = Math.min(box.right,pr.right);
      }
      if (p.tagName === 'IFRAME' || /(hidden|auto|scroll|clip)/.test(css.overflowY)) {
        box.top = Math.max(box.top,pr.top); box.bottom = Math.min(box.bottom,pr.bottom);
      }
    }
    return box.right-box.left >= 3 && box.bottom-box.top >= 3 ? box : null;
  }
  function deepHit(x,y) {
    var root = document, hit = null;
    for (var i = 0; root && root.elementFromPoint && i < 12; i++) {
      var next = root.elementFromPoint(x,y);
      if (!next || next === hit) break;
      hit = next;
      if (hit.shadowRoot && hit.shadowRoot.elementFromPoint) root = hit.shadowRoot;
      else if (hit.tagName === 'IFRAME' || hit.tagName === 'FRAME') {
        try {
          var doc = hit.contentDocument; if (!doc) break;
          var r = hit.getBoundingClientRect(), sx = r.width/(hit.offsetWidth || r.width || 1);
          var sy = r.height/(hit.offsetHeight || r.height || 1);
          x = (x-r.left)/sx-hit.clientLeft; y = (y-r.top)/sy-hit.clientTop; root = doc;
        } catch (ignored) { break; }
      } else break;
    }
    return hit;
  }
  function hitPoint(e) {
    var b = clipped(e); if (!b) return null;
    var x = (b.left+b.right)/2, y = (b.top+b.bottom)/2;
    var points = [[x,y],[x,b.top+2],[x,b.bottom-2],[b.left+2,y],[b.right-2,y]];
    for (var i = 0; i < points.length; i++) {
      var hit = deepHit(points[i][0],points[i][1]);
      if (hit && contains(e,hit)) return {x:points[i][0],y:points[i][1]};
    }
    return null;
  }
  function styleRoot(root) {
    if (!enabled) return;
    for (var i = 0; i < styled.length; i++) if (styled[i].root === root && styled[i].style.parentNode) return;
    var doc = root.ownerDocument || root, style = doc.createElement('style');
    style.textContent = '[data-lantern-tv-focus="on"]{outline:4px solid #5ee0bc!important;outline-offset:3px!important;box-shadow:0 0 0 6px rgba(16,23,29,.85)!important}';
    (root.head || (root.nodeType === 9 ? root.documentElement : root)).appendChild(style);
    styled.push({root:root,style:style});
  }
  function candidates() {
    if (Date.now()-cachedAt < 280) return cached.filter(valid);
    var result = [], visited = 0;
    function scan(root,depth) {
      if (!root || depth > 6 || visited >= 8000) return;
      styleRoot(root);
      var nodes = root.querySelectorAll('*');
      for (var i = 0; i < nodes.length && visited < 8000; i++,visited++) {
        var e = nodes[i], frame = e.tagName === 'IFRAME' || e.tagName === 'FRAME';
        if (frame) {
          try { if (e.contentDocument && e.contentDocument.documentElement) { scan(e.contentDocument,depth+1); continue; } } catch (ignored) { }
          if (valid(e)) result.push(e); continue;
        }
        if (e.shadowRoot) scan(e.shadowRoot,depth+1);
        var strong = e.matches && e.matches(semanticSelector);
        var semantic = strong || (e.hasAttribute('tabindex') && Number(e.getAttribute('tabindex')) >= 0);
        var custom = false;
        if (!semantic && /^(DIV|SPAN|LI|IMG|SVG|H[1-6])$/.test(e.tagName)) {
          var css = owner(e).getComputedStyle(e);
          if (css.cursor === 'pointer') {
            var p = e.parentElement;
            custom = !p || owner(p).getComputedStyle(p).cursor !== 'pointer';
          }
        }
        // Generic app roots / scroll regions are not a single giant button.
        // Prefer their real controls; negative tabindex remains valid for actual
        // buttons, ARIA widgets and script-bound pointer cards.
        if (!strong && e.querySelector('a[href],button,input,select,textarea,[role="button"],[role="menuitem"]')) {
          semantic = false; custom = false;
        }
        if ((semantic || custom) && valid(e)) result.push(e);
      }
    }
    scan(document,0); cached = result; cachedAt = Date.now(); return result;
  }
  function unmark() { if (focused) focused.removeAttribute('data-lantern-tv-focus'); }
  function current() { return focused && valid(focused) ? focused : null; }
  function mark(e) {
    unmark(); focused = e;
    if (!e.hasAttribute('tabindex') && !/^(A|AREA|BUTTON|INPUT|SELECT|TEXTAREA|IFRAME|SUMMARY)$/.test(e.tagName)) {
      e.setAttribute('tabindex','-1'); e.setAttribute('data-lantern-tv-tabindex','added');
    }
    e.setAttribute('data-lantern-tv-focus','on');
    try { e.focus({preventScroll:true}); } catch (ignored) { e.focus(); }
    try { e.scrollIntoView({block:'nearest',inline:'nearest',behavior:'auto'}); }
    catch (ignored) { e.scrollIntoView(false); }
  }
  function moveNode(e,dx,dy) {
    var oldX = e.scrollLeft, oldY = e.scrollTop;
    var oldStyle = e.style.getPropertyValue('scroll-behavior'), priority = e.style.getPropertyPriority('scroll-behavior');
    e.style.setProperty('scroll-behavior','auto','important');
    if (dx) e.scrollLeft += dx; if (dy) e.scrollTop += dy;
    var moved = Math.abs(e.scrollLeft-oldX)>0.1 || Math.abs(e.scrollTop-oldY)>0.1;
    if (oldStyle) e.style.setProperty('scroll-behavior',oldStyle,priority); else e.style.removeProperty('scroll-behavior');
    return moved;
  }
  function documentScroll(doc,dx,dy) {
    var root = doc.scrollingElement || doc.documentElement, w = doc.defaultView;
    var locked = (dy && (/(hidden|clip)/.test(w.getComputedStyle(doc.documentElement).overflowY) ||
      (doc.body && /(hidden|clip)/.test(w.getComputedStyle(doc.body).overflowY)))) ||
      (dx && /(hidden|clip)/.test(w.getComputedStyle(doc.documentElement).overflowX));
    return !locked && moveNode(root,dx,dy);
  }
  function scrollByAt(dx,dy,x,y,force) {
    var v = viewport(), px = v.left+Math.max(0.01,Math.min(0.99,x))*v.width;
    var py = v.top+Math.max(0.01,Math.min(0.99,y))*v.height;
    var start = deepHit(px,py), opaque = !!(start && /^(IFRAME|FRAME)$/.test(start.tagName));
    if (force && documentScroll(document,dx,dy)) return {moved:true,opaque:false};
    for (var p = start, i = 0; p && i < 80; p = parent(p),i++) {
      var doc = p.ownerDocument, css = owner(p).getComputedStyle(p);
      if (p === doc.documentElement || p === doc.body) {
        if (documentScroll(doc,dx,dy)) return {moved:true,opaque:opaque};
      } else {
        var sx = dx && /(auto|scroll|overlay)/.test(css.overflowX) && p.scrollWidth>p.clientWidth+1;
        var sy = dy && /(auto|scroll|overlay)/.test(css.overflowY) && p.scrollHeight>p.clientHeight+1;
        if ((sx || sy) && moveNode(p,sx ? dx : 0,sy ? dy : 0)) return {moved:true,opaque:opaque};
      }
    }
    return {moved:documentScroll(document,dx,dy),opaque:opaque};
  }
  function remoteScroll(dx,dy,x,y,force) {
    var v = viewport(); return scrollByAt(dx*v.width,dy*v.height,x,y,force);
  }
  function scrollDirection(direction,active) {
    var v = viewport(), pt = active && hitPoint(active);
    var x = pt ? (pt.x-v.left)/v.width : 0.5, y = pt ? (pt.y-v.top)/v.height : 0.5;
    return scrollByAt(direction==='left' ? -v.width*0.58 : direction==='right' ? v.width*0.58 : 0,
      direction==='up' ? -v.height*0.65 : direction==='down' ? v.height*0.65 : 0,x,y,false).moved;
  }
  function move(direction) {
    if (!enabled) return false;
    var items = candidates(), active = current(), best = null, score = Infinity, scrollScore = Infinity, v = viewport();
    // A popup or manual scroll can make the previous target unreachable.
    // Start again among visible controls instead of navigating behind it.
    if (active && !hitPoint(active)) active = null;
    var from = active && rect(active), horizontal = direction==='left' || direction==='right';
    for (var i = 0; i < items.length; i++) {
      var e = items[i]; if (e===active || (active && (contains(e,active) || contains(active,e)))) continue;
      var to = rect(e), pt = hitPoint(e);
      if (clipped(e) && !pt) continue;
      var value;
      if (!from) {
        if (!pt) continue;
        value = Math.max(0,to.top-v.top)*v.width+Math.max(0,to.left-v.left);
      } else {
        var fx=(from.left+from.right)/2, fy=(from.top+from.bottom)/2;
        var tx=(to.left+to.right)/2, ty=(to.top+to.bottom)/2;
        var forward=direction==='left' ? fx-tx : direction==='right' ? tx-fx : direction==='up' ? fy-ty : ty-fy;
        if (forward<3) continue;
        var cross=horizontal ? Math.abs(ty-fy) : Math.abs(tx-fx);
        var overlap=horizontal ? to.bottom>from.top && to.top<from.bottom : to.right>from.left && to.left<from.right;
        value=forward+cross*2.5+(overlap ? 0 : 180);
      }
      if (pt && value<score) { score=value; best=e; }
      else if (!pt && value<scrollScore) scrollScore=value;
    }
    // A nearby card just below the viewport should cause a small scroll before
    // focus jumps across the screen to a fixed corner button. Never mark a
    // target until its hit point is visible (including when a modal covers it).
    if (scrollScore < score && scrollDirection(direction,active)) return true;
    if (best) { mark(best); return true; }
    return scrollDirection(direction,active);
  }
  function point() {
    if (!enabled) return null;
    var active=current(), pt=active && hitPoint(active); if (!pt) return null;
    var v=viewport(); return {x:(pt.x-v.left)/v.width,y:(pt.y-v.top)/v.height};
  }
  function bounds() {
    var active=current(); if (!enabled || !active || !hitPoint(active)) return null;
    var r=clipped(active),v=viewport(); if (!r) return null;
    return {left:(r.left-v.left)/v.width,top:(r.top-v.top)/v.height,right:(r.right-v.left)/v.width,bottom:(r.bottom-v.top)/v.height};
  }
  function setEnabled(value) {
    enabled=!!value;
    if (enabled) styleRoot(document);
    else {
      unmark();focused=null;
      for (var i=0;i<styled.length;i++) {
        var s=styled[i];if (s.style.parentNode) s.style.parentNode.removeChild(s.style);
        var added=s.root.querySelectorAll('[data-lantern-tv-tabindex="added"]');
        for (var k=0;k<added.length;k++) { added[k].removeAttribute('tabindex');added[k].removeAttribute('data-lantern-tv-tabindex'); }
      }
      styled=[];cachedAt=0;
    }
  }
  function pointerSelection(event) {
    if (!enabled) return;
    var items=candidates();
    for (var n=event.target,i=0;n && i<40;n=parent(n),i++) {
      if (items.indexOf(n)>=0) { unmark();focused=n;n.setAttribute('data-lantern-tv-focus','on');return; }
    }
  }
  document.addEventListener('touchstart',pointerSelection,true);
  document.addEventListener('mousedown',pointerSelection,true);
  window.__lanternTvFocusV1={setEnabled:setEnabled,move:move,point:point,bounds:bounds,remoteScroll:remoteScroll,scrollByAt:scrollByAt};
})();
