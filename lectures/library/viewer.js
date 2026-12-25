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

  const THEME_FONTS = deck.theme_fonts || {major:'Calibri Light', minor:'Calibri'};
  function fontStack(name) {
    if (!name) return '';
    const resolved = name.startsWith('+mj') ? THEME_FONTS.major : name.startsWith('+mn') ? THEME_FONTS.minor : name;
    const fallback = /light/i.test(resolved) ? 'Carlito, Calibri, "Segoe UI Light", "Helvetica Neue", Arial, sans-serif'
      : /mono|courier|consolas|menlo/i.test(resolved) ? 'Consolas, Menlo, "Courier New", monospace' : 'Carlito, Calibri, "Segoe UI", "Helvetica Neue", Arial, sans-serif';
    return `"${resolved.replace(/"/g, '')}", ${fallback}`;
  }
  // Bullets drawn in symbol fonts: map the common Wingdings and Symbol characters to Unicode.
  const SYMBOL_BULLETS = {'§':'■', 'Ø':'➢', 'ü':'✓', 'q':'❑', 'v':'❖', 'n':'■', 'l':'●', 'o':'○', 'p':'■', 'à':'➔', 'è':'➔', 'Ü':'➢', 'ª':'●', '·':'•', 'Þ':'➢', 'ð':'➔', 'Ÿ':'•', 'w':'◆', 'u':'◆', 'Ö':'↓'};
  function bulletChar(bullet, font) {
    const char = bullet.char || bullet.value || '•';
    if (/wingdings|symbol|webdings/i.test(font || '')) return SYMBOL_BULLETS[char] || '•';
    return char;
  }
  function roman(n) {
    let out = '';
    for (const [value, letters] of [[1000,'m'],[900,'cm'],[500,'d'],[400,'cd'],[100,'c'],[90,'xc'],[50,'l'],[40,'xl'],[10,'x'],[9,'ix'],[5,'v'],[4,'iv'],[1,'i']]) while (n >= value) { out += letters; n -= value; }
    return out;
  }
  function numberLabel(scheme, n) {
    const alpha = String.fromCharCode(96 + ((n - 1) % 26) + 1);
    const core = /^alphaLc/.test(scheme) ? alpha : /^alphaUc/.test(scheme) ? alpha.toUpperCase() : /^romanLc/.test(scheme) ? roman(n) : /^romanUc/.test(scheme) ? roman(n).toUpperCase() : String(n);
    return /ParenBoth$/.test(scheme) ? `(${core})` : /ParenR$/.test(scheme) ? `${core})` : /Plain$/.test(scheme) ? core : `${core}.`;
  }

  // One paragraph list → HTML. Values in `resolved` come from tools/enrich_json.py (layout, master and theme);
  // the older paragraph_format and bullet fields are used for decks that were not enriched.
  function paragraphsHtml(paragraphs, block, options = {}) {
    const fontScale = (options.fontScale ?? 100000) / 100000, lineReduction = (options.lineReduction || 0) / 100000;
    paragraphs = paragraphs.slice();
    // Trailing empty lines take space but show nothing; drop them so anchoring and fitting match PowerPoint.
    while (paragraphs.length > 1 && !(paragraphs[paragraphs.length - 1].text ?? (paragraphs[paragraphs.length - 1].runs || []).map(r => r.text).join('')).trim()) paragraphs.pop();
    let lastSize = null;
    const counters = [];
    return paragraphs.map(paragraph => {
      const resolved = paragraph.resolved;
      const level = paragraph.level || 0;
      const text = paragraph.text ?? (paragraph.runs || []).map(run => run.text).join('');
      const empty = !text.trim();
      const firstSized = (paragraph.runs || []).find(run => run.style?.sz);
      const sizePt = (firstSized ? Number(firstSized.style.sz) / 100 : resolved?.sz ? resolved.sz / 100 : lastSize || defaultSize(block, level)) * fontScale;
      lastSize = sizePt / fontScale;
      const fontCqw = pt(sizePt);
      const runs = (paragraph.runs || []).map(run => {
        const style = run.style || {};
        const decorations = [style.underline || run.underline ? 'underline' : '', style.strike ? 'line-through' : ''].filter(Boolean);
        const font = style.font_resolved || style.font;
        const css = [style.sz ? `font-size:${pt(Number(style.sz) / 100 * fontScale).toFixed(3)}cqw` : '',
          style.bold != null ? `font-weight:${style.bold ? 700 : 400}` : '', style.italic != null ? `font-style:${style.italic ? 'italic' : 'normal'}` : '',
          decorations.length ? `text-decoration:${decorations.join(' ')}` : '',
          resolveColor(style.color) ? `color:${resolveColor(style.color)}` : '',
          font && font !== resolved?.font ? `font-family:${fontStack(font)}` : '',
          style.baseline ? `vertical-align:${Number(style.baseline) > 0 ? 'super' : 'sub'};font-size:${(fontCqw * .7).toFixed(3)}cqw` : ''].filter(Boolean).join(';');
        if (run.text === '\n') return '<br>';
        const href = /^https:\/\//.test(style.hlink || '') ? style.hlink : '';
        if (href) return `<a class="json-link" href="${escapeHtml(href)}" target="_blank" rel="noopener" style="${css}${resolveColor({type:'schemeClr', value:'hlink'}) ? `;color:${resolveColor({type:'schemeClr', value:'hlink'})}` : ''}">${escapeHtml(run.text)}</a>`;
        return `<span style="${css}">${escapeHtml(run.text)}</span>`;
      }).join('');
      const format = paragraph.paragraph_format || {};
      const marL = resolved?.marL != null ? emu(resolved.marL) : format.marL != null ? emu(format.marL) : level * emu(457200);
      const indent = resolved?.indent != null ? emu(resolved.indent) : format.indent != null ? emu(format.indent) : 0;
      const bullet = resolved ? resolved.bullet || {type:'none'} : paragraph.bullet || {type:'none'};
      let label = '';
      counters.length = level + 1;
      if (!empty && bullet.type === 'number') {
        counters[level] = (counters[level] || (bullet.start_at || 1) - 1) + 1;
        label = numberLabel(bullet.scheme || 'arabicPeriod', counters[level]);
      } else if (!empty) counters[level] = 0;
      if (!empty && bullet.type === 'char') label = bulletChar(bullet, resolved?.bu_font);
      const alignment = {ctr:'center', r:'right', just:'justify', dist:'justify'}[resolved?.algn || paragraph.alignment] || 'left';
      const lnSpec = resolved?.lnSpc || format.lnSpc;
      const ln = lnSpec?.spcPct != null ? (1.2 * Math.max(.5, Number(lnSpec.spcPct) / 100000 - lineReduction)).toFixed(3)
        : lnSpec?.spcPts != null ? `${pt(Number(lnSpec.spcPts) / 100).toFixed(3)}cqw` : (1.2 * (1 - lineReduction)).toFixed(3);
      const color = resolveColor(resolved?.color);
      const css = [`text-align:${alignment}`, `font-size:${fontCqw.toFixed(3)}cqw`, `line-height:${ln}`,
        `padding-left:${marL.toFixed(3)}cqw`, `text-indent:${(label ? indent : Math.max(indent, 0)).toFixed(3)}cqw`,
        `margin-top:${spacing(resolved?.spcBef || format.spcBef, fontCqw).toFixed(3)}cqw`, `margin-bottom:${spacing(resolved?.spcAft || format.spcAft, fontCqw).toFixed(3)}cqw`,
        color ? `color:${color}` : '', resolved?.bold ? 'font-weight:700' : '', resolved?.italic ? 'font-style:italic' : '',
        resolved?.font ? `font-family:${fontStack(resolved.font)}` : ''].filter(Boolean).join(';');
      let bulletHtml = '';
      if (label) {
        const bulletColor = resolveColor(resolved?.bu_color) || color;
        const bulletSize = resolved?.bu_size_pct ? fontCqw * resolved.bu_size_pct / 100000 : null;
        const bulletWidth = indent < 0 ? -indent : fontCqw * (bullet.type === 'number' ? 1.4 : .9);
        const bulletCss = [`width:${bulletWidth.toFixed(3)}cqw`, bulletColor ? `color:${bulletColor}` : '', bulletSize ? `font-size:${bulletSize.toFixed(3)}cqw` : '',
          bullet.type === 'char' && resolved?.bu_font && !/wingdings|symbol|webdings/i.test(resolved.bu_font) ? `font-family:${fontStack(resolved.bu_font)}` : ''].filter(Boolean).join(';');
        bulletHtml = `<span class="json-bullet" style="${bulletCss}">${escapeHtml(label)}</span>`;
      }
      return `<p style="${css}">${bulletHtml}${runs || escapeHtml(text) || '&nbsp;'}</p>`;
    }).join('');
  }
  function paragraphHtml(block, options) {
    const paragraphs = block.rich_paragraphs?.length ? block.rich_paragraphs : (block.paragraphs || []).map(text => ({text, runs:[]}));
    return paragraphsHtml(paragraphs, block, options);
  }

  const PATHS = {
    rect: 'M0 0H100V100H0Z',
    roundRect: 'M12 0H88Q100 0 100 12V88Q100 100 88 100H12Q0 100 0 88V12Q0 0 12 0Z',
    snip1Rect: 'M0 0H85L100 15V100H0Z',
    ellipse: 'M50 0A50 50 0 1 1 49.99 0Z',
    diamond: 'M50 0L100 50L50 100L0 50Z',
    flowChartDecision: 'M50 0L100 50L50 100L0 50Z',
    flowChartProcess: 'M0 0H100V100H0Z',
    flowChartAlternateProcess: 'M12 0H88Q100 0 100 12V88Q100 100 88 100H12Q0 100 0 88V12Q0 0 12 0Z',
    flowChartTerminator: 'M20 0H80A20 50 0 0 1 80 100H20A20 50 0 0 1 20 0Z',
    flowChartDocument: 'M0 0H100V80Q75 65 50 82T0 85Z',
    parallelogram: 'M25 0H100L75 100H0Z',
    trapezoid: 'M25 0H75L100 100H0Z',
    triangle: 'M50 0L100 100H0Z',
    rtTriangle: 'M0 0L100 100H0Z',
    rightArrow: 'M0 25H65V0L100 50L65 100V75H0Z',
    leftArrow: 'M100 25H35V0L0 50L35 100V75H100Z',
    upArrow: 'M25 100V35H0L50 0L100 35H75V100Z',
    downArrow: 'M25 0V65H0L50 100L100 65H75V0Z',
    leftRightArrow: 'M0 50L22 0V25H78V0L100 50L78 100V75H22V100Z',
    upDownArrow: 'M50 0L100 22H75V78H100L50 100L0 78H25V22H0Z',
    notchedRightArrow: 'M0 25H65V0L100 50L65 100V75H0L12 50Z',
    chevron: 'M0 0H75L100 50L75 100H0L25 50Z',
    homePlate: 'M0 0H75L100 50L75 100H0Z',
    pentagon: 'M50 0L100 38L81 100H19L0 38Z',
    hexagon: 'M25 0H75L100 50L75 100H25L0 50Z',
    octagon: 'M29 0H71L100 29V71L71 100H29L0 71V29Z',
    plus: 'M33 0H67V33H100V67H67V100H33V67H0V33H33Z',
    star5: 'M50 0L61 35H98L68 57L79 92L50 70L21 92L32 57L2 35H39Z',
    flowChartCollate: 'M0 0H100L0 100H100Z',
    irregularSeal2: 'M50 0L60 30L95 20L72 48L100 70L65 70L60 100L45 75L15 95L25 62L0 45L30 35L20 5Z',
    wedgeRectCallout: 'M0 0H100V82H40L20 100L25 82H0Z',
    wedgeRoundRectCallout: 'M12 0H88Q100 0 100 12V70Q100 82 88 82H40L20 100L25 82H12Q0 82 0 70V12Q0 0 12 0Z',
    wedgeEllipseCallout: 'M50 0A50 41 0 1 1 30 79L15 100L22 74A50 41 0 0 1 50 0Z',
    cloudCallout: 'M20 30Q20 5 45 12Q60 0 75 15Q100 15 95 40Q105 60 85 70Q80 95 55 85Q35 100 25 80Q0 80 5 55Q-5 35 20 30Z',
    cloud: 'M20 30Q20 5 45 12Q60 0 75 15Q100 15 95 40Q105 60 85 70Q80 95 55 85Q35 100 25 80Q0 80 5 55Q-5 35 20 30Z',
    smileyFace: 'M50 0A50 50 0 1 1 49.99 0Z',
    donut: 'M50 0A50 50 0 1 1 49.99 0ZM50 25A25 25 0 1 0 50.01 25Z',
    can: 'M0 12A50 12 0 0 1 100 12V88A50 12 0 0 1 0 88Z',
    flowChartMagneticDisk: 'M0 12A50 12 0 0 1 100 12V88A50 12 0 0 1 0 88Z',
    cube: 'M0 25L25 0H100V75L75 100H0Z',
    foldedCorner: 'M0 0H100V85L85 100H0Z',
  };
  const OPEN_PATHS = {
    rightBrace: 'M0 0Q50 0 50 10V40Q50 50 100 50Q50 50 50 60V90Q50 100 0 100',
    leftBrace: 'M100 0Q50 0 50 10V40Q50 50 0 50Q50 50 50 60V90Q50 100 100 100',
    leftBracket: 'M100 0Q0 0 0 10V90Q0 100 100 100',
    rightBracket: 'M0 0Q100 0 100 10V90Q100 100 0 100',
    arc: 'M50 0A50 50 0 0 1 100 50',
  };
  const LINE_GEOMETRIES = ['line', 'lineInv', 'straightConnector1', 'bentConnector2', 'bentConnector3', 'bentConnector4', 'curvedConnector2', 'curvedConnector3', 'curvedConnector4'];

  // Line and fill after the shape style (resolved_shape), falling back to what the slide itself wrote.
  function lineOf(block) {
    const line = {...(block.line || {}), ...(block.resolved_shape?.line || {})};
    if (block.resolved_shape?.line && !('color' in block.resolved_shape.line) && block.line?.color) line.color = block.line.color;
    const color = line.color === 'none' ? '' : resolveColor(line.color);
    return {...line, css:color};
  }
  function fillOf(block) {
    const fill = block.resolved_shape && 'fill' in block.resolved_shape ? block.resolved_shape.fill : block.fill;
    return fill === 'none' ? '' : resolveColor(fill);
  }
  const DASHES = {dash:'4 3', sysDash:'3 1', sysDot:'1 1', dot:'1 2', dashDot:'4 2 1 2', lgDash:'8 3', lgDashDot:'8 3 1 3', sysDashDot:'3 1 1 1'};

  function shapeHtml(block) {
    const geometry = block.geometry?.name || null;
    const fill = fillOf(block);
    const line = lineOf(block);
    const isOpen = Object.hasOwn(OPEN_PATHS, geometry);
    const stroke = line.css || (isOpen && !block.resolved_shape ? 'rgb(36,60,47)' : '');
    if (!fill && !stroke) return '';
    const strokeWidth = Math.max(emu(line.width_emu || 9525), .06);
    const dash = DASHES[line.dash] ? ` stroke-dasharray="${DASHES[line.dash].split(' ').map(v => (v * strokeWidth).toFixed(3)).join(' ')}"` : '';
    const strokeCss = stroke ? `stroke:${stroke};stroke-width:${strokeWidth.toFixed(3)}cqw` : 'stroke:none';
    const common = `vector-effect="non-scaling-stroke" style="fill:${isOpen ? 'none' : fill || 'none'};${strokeCss}"${dash}`;
    return `<svg class="json-shape" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="${OPEN_PATHS[geometry] || PATHS[geometry] || PATHS.rect}" ${common}/></svg>`;
  }

  // Lines and connectors are drawn on a slide-sized canvas in EMU so arrowheads keep their shape.
  let markerId = 0;
  function lineHtml(block, frame) {
    const line = lineOf(block);
    const stroke = line.css || (block.resolved_shape ? '' : 'rgb(36,60,47)');
    if (!stroke) return '';
    const b = block.bounds_emu || {};
    let [x1, y1, x2, y2] = [frame.x, frame.y, frame.x + frame.w, frame.y + frame.h].map((v, i) => v * (i % 2 ? height : width) / 100);
    if (b.flipH) [x1, x2] = [x2, x1];
    if (b.flipV) [y1, y2] = [y2, y1];
    if (block.geometry?.name === 'lineInv') [y1, y2] = [y2, y1];
    const strokeWidth = Math.max(line.width_emu || 9525, 6350);
    const geometry = block.geometry?.name || '';
    let d = `M${x1} ${y1}L${x2} ${y2}`;
    const rotation = (b.rotation_60000deg || 0) / 60000;
    if (/^bentConnector[34]$/.test(geometry)) {
      const vertical = rotation % 180 === 90;
      const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
      d = vertical ? `M${x1} ${y1}L${x1} ${my}L${x2} ${my}L${x2} ${y2}` : `M${x1} ${y1}L${mx} ${y1}L${mx} ${y2}L${x2} ${y2}`;
    } else if (geometry === 'bentConnector2') d = `M${x1} ${y1}L${x2} ${y1}L${x2} ${y2}`;
    else if (/^curvedConnector/.test(geometry)) { const mx = (x1 + x2) / 2; d = `M${x1} ${y1}C${mx} ${y1} ${mx} ${y2} ${x2} ${y2}`; }
    const size = {sm:2, med:3, lg:5};
    const marker = (end, start) => {
      if (!end || end.type === 'none') return ['', ''];
      const id = `m${++markerId}`, w = size[end.w] || 3, l = size[end.len] || 3;
      const shape = end.type === 'oval' ? `<ellipse cx="5" cy="5" rx="5" ry="5"/>` : end.type === 'diamond' ? `<path d="M0 5L5 0L10 5L5 10Z"/>` : end.type === 'arrow' ? `<path d="M0 0L10 5L0 10" fill="none" stroke="${stroke}" stroke-width="1.5"/>` : `<path d="M0 0L10 5L0 10Z"/>`;
      return [`<marker id="${id}" viewBox="0 0 10 10" refX="${end.type === 'triangle' || end.type === 'arrow' || end.type === 'stealth' ? 9 : 5}" refY="5" markerWidth="${l}" markerHeight="${w}" orient="${start ? 'auto-start-reverse' : 'auto'}" markerUnits="strokeWidth" fill="${stroke}">${shape}</marker>`, ` marker-${start ? 'start' : 'end'}="url(#${id})"`];
    };
    const [headDef, headAttr] = marker(line.headEnd || line.head_end, true), [tailDef, tailAttr] = marker(line.tailEnd || line.tail_end, false);
    const dash = DASHES[line.dash] ? ` stroke-dasharray="${DASHES[line.dash].split(' ').map(v => v * strokeWidth).join(' ')}"` : '';
    const transform = rotation && !/^bentConnector/.test(geometry) ? ` transform="rotate(${rotation} ${(x1 + x2) / 2} ${(y1 + y2) / 2})"` : '';
    return `<svg class="json-line" viewBox="0 0 ${width} ${height}" aria-hidden="true"><defs>${headDef}${tailDef}</defs><path d="${d}" fill="none" stroke="${stroke}" stroke-width="${strokeWidth}"${dash}${headAttr}${tailAttr}${transform}/></svg>`;
  }

  function textHtml(block) {
    const box = {...(block.resolved_box || {}), ...Object.fromEntries(Object.entries(block.text_box || {}).filter(([, v]) => v != null))};
    const isTitle = ['title', 'ctrTitle'].includes(block.placeholder);
    const anchor = box.anchor || (isTitle ? 'ctr' : 't');
    const inset = (key, fallback) => emu(box[key] != null ? box[key] : fallback);
    const css = [`justify-content:${{t:'flex-start', ctr:'center', b:'flex-end', just:'flex-start', dist:'space-between'}[anchor] || 'flex-start'}`,
      `padding:${inset('tIns', 45720).toFixed(3)}cqw ${inset('rIns', 91440).toFixed(3)}cqw ${inset('bIns', 45720).toFixed(3)}cqw ${inset('lIns', 91440).toFixed(3)}cqw`,
      box.wrap === 'none' ? 'white-space:nowrap' : '', box.vert === 'vert270' ? 'writing-mode:sideways-lr' : box.vert === 'vert' ? 'writing-mode:vertical-rl' : ''].filter(Boolean).join(';');
    const fit = box.auto_fit === 'normAutofit' ? ' data-fit="shrink"' : '';
    const options = {fontScale:box.auto_fit === 'normAutofit' ? box.font_scale : 100000, lineReduction:box.auto_fit === 'normAutofit' ? box.line_reduction : 0};
    return `<div class="json-text"${fit} style="${css}">${paragraphHtml(block, options)}</div>`;
  }

  function borderCss(side, value) {
    if (!value || value === 'none') return `border-${side}:none`;
    const color = resolveColor(value.color);
    return color ? `border-${side}:${Math.max(emu(value.width_emu || 12700), .05).toFixed(3)}cqw solid ${color}` : `border-${side}:none`;
  }
  function tableHtml(block, frame) {
    if (!block.cells) {
      const rows = (block.rows || []).map((row, rowIndex) => `<tr>${row.map(cell => rowIndex ? `<td>${escapeHtml(cell)}</td>` : `<th>${escapeHtml(cell)}</th>`).join('')}</tr>`).join('');
      return `<div class="json-object json-table plain" style="${frame}"><table>${rows}</table></div>`;
    }
    const total = (block.column_widths_emu || []).reduce((a, b) => a + b, 0) || 1;
    const cols = (block.column_widths_emu || []).map(w => `<col style="width:${(w / total * 100).toFixed(3)}%">`).join('');
    const heights = block.row_heights_emu || [];
    const rows = block.cells.map((row, r) => `<tr style="height:${emu(heights[r] || 0).toFixed(3)}cqw">${row.map(cell => {
      if (cell.hMerge || cell.vMerge) return '';
      const fill = cell.fill && cell.fill !== 'none' ? resolveColor(cell.fill) : '';
      const m = cell.margins || {};
      const css = [fill ? `background:${fill}` : '', ...['left', 'right', 'top', 'bottom'].map(side => borderCss(side, cell.borders?.[side])),
        `padding:${emu(m.marT ?? 45720).toFixed(3)}cqw ${emu(m.marR ?? 91440).toFixed(3)}cqw ${emu(m.marB ?? 45720).toFixed(3)}cqw ${emu(m.marL ?? 91440).toFixed(3)}cqw`,
        `vertical-align:${{t:'top', ctr:'middle', b:'bottom'}[cell.anchor] || 'top'}`].filter(Boolean).join(';');
      const span = `${cell.gridSpan > 1 ? ` colspan="${cell.gridSpan}"` : ''}${cell.rowSpan > 1 ? ` rowspan="${cell.rowSpan}"` : ''}`;
      return `<td${span} style="${css}">${paragraphsHtml(cell.paragraphs || [], {}, {})}</td>`;
    }).join('')}</tr>`).join('');
    return `<div class="json-object json-table styled" style="${frame}"><table><colgroup>${cols}</colgroup>${rows}</table></div>`;
  }

  function renderObject(block, context = {sx:100 / width, sy:100 / height, tx:0, ty:0}) {
    const bounds = block.bounds_emu || {};
    if (['sldNum', 'dt', 'ftr'].includes(block.placeholder)) return '';
    if (block.kind === 'group') {
      const transform = block.group_transform || {}, offset = transform.off || {}, extent = transform.ext || {}, childOffset = transform.child_off || {}, childExtent = transform.child_ext || {};
      // A child at c maps to off + (c - chOff) * ext / chExt on the parent.
      const scaleX = childExtent.width ? (extent.width || bounds.width) / childExtent.width : 1, scaleY = childExtent.height ? (extent.height || bounds.height) / childExtent.height : 1;
      const childContext = childExtent.width ? {sx:context.sx * scaleX, sy:context.sy * scaleY, tx:context.tx + context.sx * ((offset.x || 0) - (childOffset.x || 0) * scaleX), ty:context.ty + context.sy * ((offset.y || 0) - (childOffset.y || 0) * scaleY)} : context;
      return [...(block.children || [])].sort((a, b) => (a.source_order ?? 0) - (b.source_order ?? 0)).map(child => renderObject(child, childContext)).join('');
    }
    const box = {x:context.tx + (bounds.x || 0) * context.sx, y:context.ty + (bounds.y || 0) * context.sy, w:(bounds.width || 0) * context.sx, h:(bounds.height || 0) * context.sy};
    const transforms = [];
    if (bounds.rotation_60000deg) transforms.push(`rotate(${bounds.rotation_60000deg / 60000}deg)`);
    const frame = `left:${box.x}%;top:${box.y}%;width:${box.w}%;height:${box.h}%;${transforms.length ? `transform:${transforms.join(' ')};` : ''}`;
    if (block.kind === 'table') return tableHtml(block, frame);
    const hasText = (block.rich_paragraphs || block.paragraphs || []).some(p => (typeof p === 'string' ? p : p.text || '').trim());
    const isLine = block.object_type === 'cxnSp' || LINE_GEOMETRIES.includes(block.geometry?.name);
    if (isLine && !hasText && !block.media_src) return lineHtml(block, box);
    const flip = (bounds.flipH || bounds.flipV) ? ` style="transform:scale(${bounds.flipH ? -1 : 1},${bounds.flipV ? -1 : 1})"` : '';
    const image = block.media_src ? `<img src="${escapeHtml(block.media_src)}" alt="${escapeHtml(block.name || 'Slide illustration')}">` : '';
    const text = hasText ? textHtml(block) : '';
    const shape = block.media_src ? '' : shapeHtml(block);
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
  // The stage holds both views, so full-screen mode shows whichever is on.
  const stage = document.createElement('div');
  stage.className = 'slide-stage';
  sourceImage.before(stage);
  stage.append(jsonView, sourceImage);
  sourceImage.hidden = true;
  const overlay = document.createElement('div');
  overlay.className = 'stage-overlay';
  overlay.innerHTML = '<span class="stage-count" aria-live="polite"></span><button type="button" class="stage-exit">Exit full screen (Esc)</button>';
  stage.append(overlay);
  const caption = document.querySelector('[data-caption]'), status = document.querySelector('[data-status]'), previous = document.querySelector('[data-prev]'), next = document.querySelector('[data-next]'), form = document.querySelector('[data-jump]'), number = form.querySelector('input'), transcript = document.querySelector('[data-text]'), links = document.querySelector('[data-links]');
  const sourceToggle = document.createElement('button');
  sourceToggle.type = 'button'; sourceToggle.textContent = 'Show PowerPoint source image';
  const fullToggle = document.createElement('button');
  fullToggle.type = 'button'; fullToggle.textContent = 'Full screen'; fullToggle.title = 'Full screen (F). Arrows, Space or a click move between slides; Esc leaves.';
  const askToggle = document.createElement('button');
  askToggle.type = 'button'; askToggle.textContent = 'Ask a question'; askToggle.title = 'Ask about this slide (Q or ?). Esc closes.';
  askToggle.setAttribute('aria-expanded', 'false');
  document.querySelector('.slide-controls').append(sourceToggle, fullToggle, askToggle);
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

  // Questions about a slide. A Q&A server answers POST {server}/ask with JSON
  // {course, deck, slide_number, slide_title, slide_text, question} -> {answer} (markdown).
  // The server address comes from content/qa.json, or ?server= in the page address.
  // Only the slide's own content and the student's question are sent.
  const qa = (() => {
    const deckUrl = new URL(window.DBMS_PAGE.deckUrl, location.href);
    const deck = deckUrl.pathname.split('/').pop().replace(/\.json$/, '');
    const configUrl = new URL('../qa.json', deckUrl);
    const settings = {server: '', course: '', timeoutSeconds: 60};
    const ready = fetch(configUrl, {cache: 'no-cache'})
      .then(r => (r.ok ? r.json() : {})).catch(() => ({}))
      .then(cfg => {
        settings.course = String(cfg.course || '');
        settings.timeoutSeconds = Number(cfg.timeout_seconds) || 60;
        const fromPage = new URLSearchParams(location.search).get('server');
        settings.server = cleanServer(fromPage || cfg.server_url || '');
      });
    function cleanServer(value) {
      try {
        const url = new URL(value);
        return /^https?:$/.test(url.protocol) ? url.href.replace(/\/+$/, '') : '';
      } catch { return ''; }
    }
    const panel = document.createElement('aside');
    panel.className = 'qa-panel'; panel.hidden = true;
    panel.setAttribute('aria-label', 'Ask a question about this slide');
    panel.innerHTML = `
      <div class="qa-head"><strong>Ask about slide <span class="qa-slide"></span></strong>
        <button type="button" class="qa-close" aria-label="Close questions">×</button></div>
      <p class="qa-note" hidden></p>
      <div class="qa-log" aria-live="polite"></div>
      <form class="qa-form">
        <label class="qa-label" for="qa-question">Your question</label>
        <textarea id="qa-question" rows="3" maxlength="2000" placeholder="For example: why does this need a transaction?"></textarea>
        <div class="qa-actions"><button type="submit" class="qa-send">Ask</button><span class="qa-hint">Ctrl+Enter sends · Esc closes</span></div>
      </form>`;
    stage.append(panel);
    const log = panel.querySelector('.qa-log'), note = panel.querySelector('.qa-note');
    const box = panel.querySelector('textarea'), send = panel.querySelector('.qa-send'), formEl = panel.querySelector('form');
    let busy = false;

    function inline(text) {
      return text.replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
        .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>');
    }
    // A small markdown subset, rendered from escaped text: paragraphs, lists, code blocks, inline code, bold.
    function markdown(source) {
      const blocks = [], lines = escapeHtml(String(source)).split('\n');
      for (let i = 0; i < lines.length;) {
        if (/^```/.test(lines[i])) {
          const code = []; i++;
          while (i < lines.length && !/^```/.test(lines[i])) code.push(lines[i++]);
          i++; blocks.push(`<pre><code>${code.join('\n')}</code></pre>`);
        } else if (/^\s*([-*]|\d+\.)\s+/.test(lines[i])) {
          const ordered = /^\s*\d+\./.test(lines[i]), items = [];
          while (i < lines.length && /^\s*([-*]|\d+\.)\s+/.test(lines[i])) items.push(`<li>${inline(lines[i++].replace(/^\s*([-*]|\d+\.)\s+/, ''))}</li>`);
          blocks.push(ordered ? `<ol>${items.join('')}</ol>` : `<ul>${items.join('')}</ul>`);
        } else if (!lines[i].trim()) { i++; }
        else {
          const para = [];
          while (i < lines.length && lines[i].trim() && !/^```|^\s*([-*]|\d+\.)\s+/.test(lines[i])) para.push(lines[i++]);
          blocks.push(`<p>${inline(para.join(' ').replace(/^#{1,6}\s+/, ''))}</p>`);
        }
      }
      return blocks.join('');
    }
    function entry(kind, html) {
      const el = document.createElement('div');
      el.className = `qa-entry qa-${kind}`; el.innerHTML = html;
      log.append(el); log.scrollTop = log.scrollHeight;
      return el;
    }
    function refresh() {
      panel.querySelector('.qa-slide').textContent = `${current}: ${slides[current - 1].title || ''}`;
      const configured = Boolean(settings.server);
      note.hidden = configured;
      note.textContent = configured ? '' : 'The Q&A server is not configured for this site, so questions cannot be sent yet. Ask your instructor in class or on the course page.';
      box.disabled = !configured; send.disabled = !configured || busy;
    }
    function setOpen(open) {
      panel.hidden = !open;
      askToggle.setAttribute('aria-expanded', String(open));
      stage.classList.toggle('qa-open', open);
      if (open) ready.then(() => { refresh(); if (!box.disabled) box.focus(); });
    }
    async function ask(question) {
      await ready;
      if (!settings.server || busy) return;
      const slide = slides[current - 1];
      const payload = {course: settings.course, deck, slide_number: current, slide_title: slide.title || '',
        slide_text: (slide.text || '').slice(0, 8000), question: question.slice(0, 2000)};
      entry('question', `<span class="qa-who">You, slide ${current}</span>${markdown(question)}`);
      const pending = entry('answer qa-pending', '<span class="qa-who">Answer</span><p>Thinking…</p>');
      busy = true; refresh();
      const controller = new AbortController();
      const slow = setTimeout(() => { pending.querySelector('p').textContent = 'Still working on it. Long answers can take up to a minute.'; }, 8000);
      const stop = setTimeout(() => controller.abort(), settings.timeoutSeconds * 1000);
      try {
        const response = await fetch(`${settings.server}/ask`, {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify(payload), signal: controller.signal, credentials: 'omit', referrerPolicy: 'no-referrer'});
        let data = null;
        try { data = await response.json(); } catch { data = null; }
        if (!response.ok) throw new Error(data?.error || `The Q&A server answered with an error (${response.status}).`);
        if (!data || typeof data.answer !== 'string') throw new Error('The Q&A server sent a reply this page cannot read.');
        pending.classList.remove('qa-pending');
        pending.innerHTML = `<span class="qa-who">Answer</span>${markdown(data.answer)}`;
        box.value = '';
      } catch (error) {
        pending.classList.remove('qa-pending'); pending.classList.add('qa-error');
        const text = error.name === 'AbortError' ? `No answer after ${settings.timeoutSeconds} seconds. Try again, or ask a shorter question.`
          : error.name === 'TypeError' ? 'Could not reach the Q&A server. Check your connection and try again.' : error.message;
        pending.innerHTML = `<span class="qa-who">Not answered</span><p>${escapeHtml(text)}</p>`;
      } finally {
        clearTimeout(slow); clearTimeout(stop); busy = false; refresh();
        if (!panel.hidden) box.focus();
      }
    }
    formEl.addEventListener('submit', event => {
      event.preventDefault();
      const question = box.value.trim();
      if (question) ask(question);
    });
    box.addEventListener('keydown', event => {
      if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); formEl.requestSubmit(); }
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); setOpen(false); askToggle.focus(); }
    });
    panel.querySelector('.qa-close').addEventListener('click', () => setOpen(false));
    askToggle.addEventListener('click', () => setOpen(panel.hidden));
    return {toggle: () => setOpen(panel.hidden), close: () => setOpen(false), isOpen: () => !panel.hidden, refresh: () => { if (!panel.hidden) refresh(); }};
  })();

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
    overlay.querySelector('.stage-count').textContent = `${current} / ${slides.length}`;
    qa.refresh();
  }
  function fromHash() { show(Number(location.hash.slice(1).match(/^\d+$/)?.[0] || new URLSearchParams(location.search).get('slide'))); }
  function go(index) { const target = Math.max(1, Math.min(slides.length, index)); if (target !== current) location.hash = String(target); }
  previous.addEventListener('click', () => go(current - 1));
  next.addEventListener('click', () => go(current + 1));
  sourceToggle.addEventListener('click', () => { sourceMode = !sourceMode; updateMode(slides[current - 1]); });
  form.addEventListener('submit', event => { event.preventDefault(); go(number.valueAsNumber); });
  // Full screen: the stage covers the window (a fixed layer), and the page asks the browser for full
  // screen too, so its toolbars go away. Leaving the browser's full screen (Esc) also closes the layer.
  const isFull = () => stage.classList.contains('pseudo-full');
  const browserFull = () => document.fullscreenElement || document.webkitFullscreenElement;
  let wasBrowserFull = false;
  function setFull(on) {
    if (on === isFull()) return;
    stage.classList.toggle('pseudo-full', on);
    if (on) {
      const root = document.documentElement, request = root.requestFullscreen || root.webkitRequestFullscreen;
      if (request) Promise.resolve(request.call(root)).catch(() => {});
    } else if (browserFull()) (document.exitFullscreen || document.webkitExitFullscreen).call(document);
    fullChanged();
  }
  function fullChanged() {
    const on = isFull();
    stage.classList.toggle('is-full', on);
    fullToggle.setAttribute('aria-pressed', String(on));
    document.body.classList.toggle('stage-locked', on);
    requestAnimationFrame(() => fitText(jsonView));
  }
  function browserFullChanged() {
    if (browserFull()) wasBrowserFull = true;
    else if (wasBrowserFull) { wasBrowserFull = false; setFull(false); }
    fullChanged();
  }
  document.addEventListener('fullscreenchange', browserFullChanged);
  document.addEventListener('webkitfullscreenchange', browserFullChanged);
  fullToggle.addEventListener('click', () => setFull(!isFull()));
  overlay.querySelector('.stage-exit').addEventListener('click', event => { event.stopPropagation(); setFull(false); });
  stage.addEventListener('click', event => {
    if (!isFull() || event.target.closest('a, button, .qa-panel')) return;
    const box = stage.getBoundingClientRect();
    go(event.clientX < box.left + box.width / 3 ? current - 1 : current + 1);
  });
  document.addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.target.closest('input, select, textarea')) return;
    const full = isFull();
    if (!full && event.target.closest('button, a, summary')) return;
    if (event.key === 'f' || event.key === 'F') { event.preventDefault(); setFull(!full); fullChanged(); return; }
    if (event.key === 'q' || event.key === 'Q' || event.key === '?') { event.preventDefault(); qa.toggle(); return; }
    if (event.key === 'Escape' && qa.isOpen()) { qa.close(); return; }
    if (event.key === 'Escape' && stage.classList.contains('pseudo-full')) { setFull(false); fullChanged(); return; }
    const keys = {ArrowLeft:current - 1, ArrowRight:current + 1, Home:1, End:slides.length};
    if (full) Object.assign(keys, {' ':current + 1, PageDown:current + 1, Enter:current + 1, ArrowDown:current + 1, PageUp:current - 1, Backspace:current - 1, ArrowUp:current - 1});
    if (Object.hasOwn(keys, event.key)) { event.preventDefault(); go(keys[event.key]); }
  });
  window.addEventListener('hashchange', fromHash);
  fromHash();
})().catch(error => {
  const status = document.querySelector('[data-status]');
  if (status) { status.textContent = error.message; status.setAttribute('role', 'alert'); }
  console.error(error);
});
