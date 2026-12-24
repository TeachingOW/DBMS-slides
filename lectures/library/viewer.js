(async () => {
  const response = await fetch(window.DBMS_PAGE.deckUrl, {cache: 'no-cache'});
  if (!response.ok) throw new Error('Reviewed presentation could not load');
  const deck = await response.json();
  const width = deck.slide_size_emu?.width || 12192000;
  const height = deck.slide_size_emu?.height || 6858000;
  const escapeHtml = value => String(value ?? '').replace(/[&<>"]/g, character => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[character]));
  const slideText = blocks => (blocks || []).flatMap(block => [...(block.paragraphs || []), ...(block.rows || []).map(row => row.join(' | ')), ...slideText(block.children)]);
  const slides = deck.slides.map(slide => ({...slide, text:slideText(slide.content).join('\n'), links:slide.website_links || slide.source_links || []}));

  // Units: every length is in cqw (1% of the slide's rendered width), so slides scale as a whole.
  const emu = value => Number(value || 0) / width * 100;
  // Arial and Helvetica, the fallbacks on most machines, are wider than Calibri.
  const FONT_SCALE = 0.92;
  const pt = points => points * 12700 / width * 100 * FONT_SCALE;
  const SCHEME_ALIAS = {tx1:'dk1', tx2:'dk2', bg1:'lt1', bg2:'lt2'};

  function hexToHsl(hex) {
    const r = parseInt(hex.slice(0, 2), 16) / 255, g = parseInt(hex.slice(2, 4), 16) / 255, b = parseInt(hex.slice(4, 6), 16) / 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2;
    if (max === min) return [0, 0, l];
    const d = max - min, s = l > .5 ? d / (2 - max - min) : d / (max + min);
    const h = max === r ? (g - b) / d + (g < b ? 6 : 0) : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return [h / 6, s, l];
  }
  function hslToRgb(h, s, l) {
    if (!s) return [l, l, l].map(v => Math.round(v * 255));
    const q = l < .5 ? l * (1 + s) : l + s - l * s, p = 2 * l - q;
    const f = t => { t = (t + 1) % 1; return t < 1 / 6 ? p + (q - p) * 6 * t : t < .5 ? q : t < 2 / 3 ? p + (q - p) * (2 / 3 - t) * 6 : p; };
    return [f(h + 1 / 3), f(h), f(h - 1 / 3)].map(v => Math.round(Math.min(1, Math.max(0, v)) * 255));
  }

  function resolveColor(value) {
    if (!value || value.type === 'none') return '';
    let hex;
    if (value.type === 'srgbClr') hex = value.value;
    if (value.type === 'sysClr') hex = value.lastClr || value.value;
    if (value.type === 'prstClr') hex = {black:'000000', white:'FFFFFF', red:'FF0000', blue:'0000FF', green:'008000', yellow:'FFFF00'}[value.value];
    if (value.type === 'schemeClr') {
      const key = SCHEME_ALIAS[value.value] || value.value;
      const themeValue = deck.theme_colors?.[key];
      hex = typeof themeValue === 'string' ? themeValue : themeValue?.lastClr || themeValue?.val;
    }
    if (!/^[0-9a-f]{6}$/i.test(hex || '')) return '';
    let [r, g, b] = [0, 2, 4].map(i => parseInt(hex.slice(i, i + 2), 16));
    if (value.lumMod != null || value.lumOff != null) {
      const [h, s, l] = hexToHsl(hex);
      const lum = Math.min(1, Math.max(0, l * (value.lumMod ?? 100000) / 100000 + (value.lumOff ?? 0) / 100000));
      [r, g, b] = hslToRgb(h, s, lum);
    }
    if (value.shade != null) [r, g, b] = [r, g, b].map(v => Math.round(v * value.shade / 100000));
    if (value.tint != null) [r, g, b] = [r, g, b].map(v => Math.round(255 - (255 - v) * value.tint / 100000));
    const alpha = value.alpha != null ? value.alpha / 100000 : 1;
    return alpha < 1 ? `rgba(${r},${g},${b},${alpha.toFixed(3)})` : `rgb(${r},${g},${b})`;
  }

  function spacing(spec, fontCqw) {
    if (!spec) return 0;
    if (spec.spcPts != null) return pt(Number(spec.spcPts) / 100);
    if (spec.spcPct != null) return fontCqw * Number(spec.spcPct) / 100000;
    return 0;
  }

  function defaultSize(block, level) {
    if (['title', 'ctrTitle'].includes(block.placeholder)) return 44;
    if (block.placeholder === 'subTitle') return 24;
    if (block.placeholder_idx != null || block.placeholder === 'body') return [28, 24, 20, 18, 18][level] || 18;
    return 18;
  }

  function paragraphHtml(block) {
    const paragraphs = (block.rich_paragraphs?.length ? block.rich_paragraphs : (block.paragraphs || []).map(text => ({text, runs:[]}))).slice();
    // Trailing empty lines take space but show nothing; drop them so anchoring and fitting match PowerPoint.
    while (paragraphs.length > 1 && !(paragraphs[paragraphs.length - 1].text || '').trim()) paragraphs.pop();
    let lastSize = null;
    return paragraphs.map(paragraph => {
      const level = paragraph.level || 0;
      const firstSized = (paragraph.runs || []).find(run => run.style?.sz);
      const sizePt = firstSized ? Number(firstSized.style.sz) / 100 : lastSize || defaultSize(block, level);
      lastSize = sizePt;
      const fontCqw = pt(sizePt);
      const runs = (paragraph.runs || []).map(run => {
        const style = run.style || {};
        const css = [style.sz ? `font-size:${pt(Number(style.sz) / 100).toFixed(3)}cqw` : '', style.bold ? 'font-weight:700' : '', style.italic ? 'font-style:italic' : '',
          [style.underline ? 'underline' : '', style.strike ? 'line-through' : ''].filter(Boolean).length ? `text-decoration:${[style.underline ? 'underline' : '', style.strike ? 'line-through' : ''].filter(Boolean).join(' ')}` : '',
          resolveColor(style.color) ? `color:${resolveColor(style.color)}` : '',
          style.baseline ? `vertical-align:${Number(style.baseline) > 0 ? 'super' : 'sub'};font-size:${(fontCqw * .7).toFixed(3)}cqw` : ''].filter(Boolean).join(';');
        return `<span style="${css}">${escapeHtml(run.text)}</span>`;
      }).join('');
      const empty = !(paragraph.text || '').trim();
      const format = paragraph.paragraph_format || {};
      const marL = format.marL != null ? emu(format.marL) : level * emu(457200);
      const indent = format.indent != null ? emu(format.indent) : 0;
      let bullet = '';
      if (!empty && paragraph.bullet?.type === 'char') bullet = escapeHtml(paragraph.bullet.value || '•');
      if (!empty && paragraph.bullet?.type === 'number') bullet = `${escapeHtml(paragraph.bullet.start_at || '1')}.`;
      const alignment = {ctr:'center', r:'right', just:'justify', dist:'justify'}[paragraph.alignment] || 'left';
      const ln = format.lnSpc?.spcPct != null ? (1.2 * Number(format.lnSpc.spcPct) / 100000).toFixed(3) : format.lnSpc?.spcPts != null ? `${pt(Number(format.lnSpc.spcPts) / 100).toFixed(3)}cqw` : '1.2';
      const css = [`text-align:${alignment}`, `font-size:${fontCqw.toFixed(3)}cqw`, `line-height:${ln}`,
        `padding-left:${marL.toFixed(3)}cqw`, `text-indent:${(bullet ? indent : Math.max(indent, 0)).toFixed(3)}cqw`,
        `margin-top:${spacing(format.spcBef, fontCqw).toFixed(3)}cqw`, `margin-bottom:${spacing(format.spcAft, fontCqw).toFixed(3)}cqw`].join(';');
      const bulletWidth = indent < 0 ? -indent : fontCqw * .9;
      const bulletHtml = bullet ? `<span class="json-bullet" style="width:${bulletWidth.toFixed(3)}cqw">${bullet}</span>` : '';
      return `<p style="${css}">${bulletHtml}${runs || escapeHtml(paragraph.text) || '&nbsp;'}</p>`;
    }).join('');
  }

  const PATHS = {
    rect: 'M0 0H100V100H0Z',
    roundRect: 'M12 0H88Q100 0 100 12V88Q100 100 88 100H12Q0 100 0 88V12Q0 0 12 0Z',
    snip1Rect: 'M0 0H85L100 15V100H0Z',
    ellipse: 'M50 0A50 50 0 1 1 49.99 0Z',
    diamond: 'M50 0L100 50L50 100L0 50Z',
    flowChartDecision: 'M50 0L100 50L50 100L0 50Z',
    triangle: 'M50 0L100 100H0Z',
    rtTriangle: 'M0 0L100 100H0Z',
    rightArrow: 'M0 25H65V0L100 50L65 100V75H0Z',
    leftArrow: 'M100 25H35V0L0 50L35 100V75H100Z',
    upArrow: 'M25 100V35H0L50 0L100 35H75V100Z',
    downArrow: 'M25 0V65H0L50 100L100 65H75V0Z',
    leftRightArrow: 'M0 50L22 0V25H78V0L100 50L78 100V75H22V100Z',
    upDownArrow: 'M50 0L100 22H75V78H100L50 100L0 78H25V22H0Z',
    chevron: 'M0 0H75L100 50L75 100H0L25 50Z',
    homePlate: 'M0 0H75L100 50L75 100H0Z',
    pentagon: 'M0 0H75L100 50L75 100H0Z',
    hexagon: 'M25 0H75L100 50L75 100H25L0 50Z',
    flowChartCollate: 'M0 0H100L0 100H100Z',
    irregularSeal2: 'M50 0L60 30L95 20L72 48L100 70L65 70L60 100L45 75L15 95L25 62L0 45L30 35L20 5Z',
    wedgeRoundRectCallout: 'M12 0H88Q100 0 100 12V70Q100 82 88 82H40L20 100L25 82H12Q0 82 0 70V12Q0 0 12 0Z',
    wedgeEllipseCallout: 'M50 0A50 41 0 1 1 30 79L15 100L22 74A50 41 0 0 1 50 0Z',
    cloudCallout: 'M20 30Q20 5 45 12Q60 0 75 15Q100 15 95 40Q105 60 85 70Q80 95 55 85Q35 100 25 80Q0 80 5 55Q-5 35 20 30Z',
    smileyFace: 'M50 0A50 50 0 1 1 49.99 0Z',
    can: 'M0 12A50 12 0 0 1 100 12V88A50 12 0 0 1 0 88Z',
    flowChartMagneticDisk: 'M0 12A50 12 0 0 1 100 12V88A50 12 0 0 1 0 88Z',
  };
  const OPEN_PATHS = {
    rightBrace: 'M0 0Q50 0 50 10V40Q50 50 100 50Q50 50 50 60V90Q50 100 0 100',
    leftBrace: 'M100 0Q50 0 50 10V40Q50 50 0 50Q50 50 50 60V90Q50 100 100 100',
    leftBracket: 'M100 0Q0 0 0 10V90Q0 100 100 100',
    rightBracket: 'M0 0Q100 0 100 10V90Q100 100 0 100',
    arc: 'M50 0A50 50 0 0 1 100 50',
  };

  function shapeHtml(block) {
    const geometry = block.geometry?.name || (block.object_type === 'cxnSp' ? 'line' : null);
    const fill = resolveColor(block.fill);
    const line = block.line || {};
    let stroke = resolveColor(line.color);
    const isLine = ['line', 'lineInv', 'straightConnector1', 'bentConnector2', 'bentConnector3', 'curvedConnector3'].includes(geometry) || block.object_type === 'cxnSp';
    const isOpen = Object.hasOwn(OPEN_PATHS, geometry);
    if ((isLine || isOpen) && !stroke) stroke = 'rgb(36,60,47)';
    if (!fill && !stroke) return '';
    const strokeWidth = Math.max(emu(line.width_emu || 12700), .06);
    const dash = line.dash && line.dash !== 'solid' ? ` stroke-dasharray="4 3"` : '';
    const strokeCss = stroke ? `stroke:${stroke};stroke-width:${strokeWidth.toFixed(3)}cqw` : 'stroke:none';
    const common = `vector-effect="non-scaling-stroke" style="fill:${isLine || isOpen ? 'none' : fill || 'none'};${strokeCss}"${dash}`;
    let shape;
    if (isLine) {
      const b = block.bounds_emu || {};
      const reversed = geometry === 'lineInv' || (b.flipH ? !b.flipV : b.flipV);
      shape = `<line x1="${reversed ? 100 : 0}" y1="0" x2="${reversed ? 0 : 100}" y2="100" ${common}/>`;
    } else {
      shape = `<path d="${OPEN_PATHS[geometry] || PATHS[geometry] || PATHS.rect}" ${common}/>`;
    }
    return `<svg class="json-shape" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">${shape}</svg>`;
  }

  function textHtml(block) {
    const box = block.text_box || {};
    const isTitle = ['title', 'ctrTitle'].includes(block.placeholder);
    const anchor = box.anchor || (isTitle ? 'ctr' : 't');
    const inset = (key, fallback) => emu(box[key] != null ? box[key] : fallback);
    const css = [`justify-content:${{t:'flex-start', ctr:'center', b:'flex-end', just:'flex-start', dist:'space-between'}[anchor] || 'flex-start'}`,
      `padding:${inset('tIns', 45720).toFixed(3)}cqw ${inset('rIns', 91440).toFixed(3)}cqw ${inset('bIns', 45720).toFixed(3)}cqw ${inset('lIns', 91440).toFixed(3)}cqw`,
      box.wrap === 'none' ? 'white-space:nowrap' : ''].filter(Boolean).join(';');
    const fit = box.auto_fit === 'normAutofit' ? ' data-fit="shrink"' : '';
    return `<div class="json-text"${fit} style="${css}">${paragraphHtml(block)}</div>`;
  }

  function renderObject(block, context = {sx:100 / width, sy:100 / height, tx:0, ty:0}) {
    const bounds = block.bounds_emu || {};
    if (['sldNum', 'dt', 'ftr'].includes(block.placeholder)) return '';
    if (block.kind === 'group') {
      const transform = block.group_transform || {}, offset = transform.off || {}, extent = transform.ext || {}, childOffset = transform.child_off || {}, childExtent = transform.child_ext || {};
      const childContext = childExtent.width ? {sx:context.sx * (extent.width || bounds.width) / childExtent.width, sy:context.sy * (extent.height || bounds.height) / childExtent.height, tx:context.tx + ((offset.x || 0) - (childOffset.x || 0)) * context.sx, ty:context.ty + ((offset.y || 0) - (childOffset.y || 0)) * context.sy} : context;
      return [...(block.children || [])].sort((a, b) => (a.source_order ?? 0) - (b.source_order ?? 0)).map(child => renderObject(child, childContext)).join('');
    }
    const x = context.tx + (bounds.x || 0) * context.sx, y = context.ty + (bounds.y || 0) * context.sy, w = (bounds.width || 0) * context.sx, h = (bounds.height || 0) * context.sy;
    const transforms = [];
    if (bounds.rotation_60000deg) transforms.push(`rotate(${bounds.rotation_60000deg / 60000}deg)`);
    const frame = `left:${x}%;top:${y}%;width:${w}%;height:${h}%;${transforms.length ? `transform:${transforms.join(' ')};` : ''}`;
    if (block.kind === 'table') {
      const rows = (block.rows || []).map((row, rowIndex) => `<tr>${row.map(cell => rowIndex ? `<td>${escapeHtml(cell)}</td>` : `<th>${escapeHtml(cell)}</th>`).join('')}</tr>`).join('');
      return `<div class="json-object json-table" style="${frame}"><table>${rows}</table></div>`;
    }
    const flip = (bounds.flipH || bounds.flipV) && block.object_type !== 'cxnSp' && block.geometry?.name !== 'line' ? ` style="transform:scale(${bounds.flipH ? -1 : 1},${bounds.flipV ? -1 : 1})"` : '';
    const image = block.media_src ? `<img src="${escapeHtml(block.media_src)}" alt="${escapeHtml(block.name || 'Slide illustration')}">` : '';
    const hasText = (block.rich_paragraphs || block.paragraphs || []).some(p => (typeof p === 'string' ? p : p.text || '').trim());
    const text = hasText ? textHtml(block) : '';
    const shape = shapeHtml(block);
    return `<div class="json-object${text ? ' has-text' : ''}" style="${frame}" aria-label="${escapeHtml(block.name || 'Slide object')}">${shape ? shape.replace('<svg ', `<svg${flip} `) : ''}${image}${text}</div>`;
  }

  function renderSlide(slide) {
    const objects = (slide.content || []).filter(block => block.bounds_emu || block.kind === 'group');
    const ordered = [...objects].sort((a, b) => (a.source_order ?? 0) - (b.source_order ?? 0));
    return `<div class="json-slide" style="aspect-ratio:${width} / ${height}" role="img" aria-label="${escapeHtml(slide.title)}">${ordered.map(block => renderObject(block)).join('')}</div>`;
  }

  // Shrink text that PowerPoint would shrink to fit its box (normal autofit and placeholders).
  function fitText(root) {
    root.querySelectorAll('.json-text[data-fit="shrink"]').forEach(box => {
      box.style.fontSize = '';
      let scale = 1;
      const paragraphs = [...box.querySelectorAll('p, p span')];
      const base = paragraphs.map(el => parseFloat(el.style.fontSize) || null);
      while (box.scrollHeight > box.clientHeight + 1 && scale > .5) {
        scale -= .05;
        paragraphs.forEach((el, i) => { if (base[i]) el.style.fontSize = `${(base[i] * scale).toFixed(3)}cqw`; });
      }
    });
  }

  const sourceImage = document.querySelector('[data-slide]');
  const jsonView = document.createElement('div');
  jsonView.className = 'json-slide-view';
  sourceImage.before(jsonView);
  sourceImage.hidden = true;
  const caption = document.querySelector('[data-caption]'), status = document.querySelector('[data-status]'), previous = document.querySelector('[data-prev]'), next = document.querySelector('[data-next]'), form = document.querySelector('[data-jump]'), number = form.querySelector('input'), transcript = document.querySelector('[data-text]'), links = document.querySelector('[data-links]');
  const sourceToggle = document.createElement('button');
  sourceToggle.type = 'button'; sourceToggle.textContent = 'Show PowerPoint source image';
  document.querySelector('.slide-controls').append(sourceToggle);
  let current = 1, sourceMode = false;
  number.max = slides.length;
  document.querySelector('[data-total]').textContent = `of ${slides.length}`;

  function updateMode(slide) {
    jsonView.hidden = sourceMode; sourceImage.hidden = !sourceMode;
    sourceToggle.textContent = sourceMode ? 'Show JSON-rendered slide' : 'Show PowerPoint source image';
    sourceToggle.setAttribute('aria-pressed', String(sourceMode));
    if (sourceMode) {
      const reference = slide.presentation?.reference;
      sourceImage.width = reference?.width || 1280; sourceImage.height = reference?.height || 720;
      sourceImage.alt = `${slide.title} — static PowerPoint reference`; sourceImage.src = reference?.media_src || '';
    }
  }

  function show(index) {
    current = Math.max(1, Math.min(slides.length, index || 1));
    const slide = slides[current - 1];
    number.value = current; previous.disabled = current === 1; next.disabled = current === slides.length;
    caption.textContent = slide.title;
    status.textContent = `Slide ${current} of ${slides.length}${slide.hidden ? ' · Hidden in PowerPoint' : ''}`;
    jsonView.innerHTML = renderSlide(slide);
    jsonView.style.setProperty('--slide-ratio', String(width / height));
    requestAnimationFrame(() => fitText(jsonView));
    transcript.textContent = slide.text || 'No selectable text on this slide.';
    links.replaceChildren(...slide.links.map(url => { const entry = document.createElement('li'), link = document.createElement('a'); link.href = url; link.textContent = url; entry.append(link); return entry; }));
    updateMode(slide);
  }
  function fromHash() { show(Number(location.hash.slice(1).match(/^\d+$/)?.[0] || new URLSearchParams(location.search).get('slide'))); }
  function go(index) { const target = Math.max(1, Math.min(slides.length, index)); if (target !== current) location.hash = String(target); }
  previous.addEventListener('click', () => go(current - 1));
  next.addEventListener('click', () => go(current + 1));
  sourceToggle.addEventListener('click', () => { sourceMode = !sourceMode; updateMode(slides[current - 1]); });
  form.addEventListener('submit', event => { event.preventDefault(); go(number.valueAsNumber); });
  document.addEventListener('keydown', event => {
    if (event.target.closest('input, button, a, summary') || event.altKey || event.ctrlKey || event.metaKey) return;
    const keys = {ArrowLeft:current - 1, ArrowRight:current + 1, Home:1, End:slides.length};
    if (Object.hasOwn(keys, event.key)) { event.preventDefault(); go(keys[event.key]); }
  });
  window.addEventListener('hashchange', fromHash);
  fromHash();
})().catch(error => {
  const status = document.querySelector('[data-status]');
  if (status) { status.textContent = error.message; status.setAttribute('role', 'alert'); }
  console.error(error);
});
