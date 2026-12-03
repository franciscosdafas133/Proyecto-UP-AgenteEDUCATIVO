// Ejercicios del prototipo educativo incluidos como práctica local de demostración.
export function iniciarPracticas(root, onMapa) {
  /* ===== Material del curso (ejemplo) ===== */
  const FRAG = {
    F1: { src: 'Unidad 3: qué es la fotosíntesis', t: 'La fotosíntesis es el proceso por el cual las plantas transforman la energía de la luz en energía química, que queda almacenada en la glucosa.' },
    F2: { src: 'Unidad 3: lo que necesita la planta', t: 'Para hacer la fotosíntesis, la planta necesita luz solar, agua, que absorbe por las raíces, y dióxido de carbono, que toma del aire a través de las hojas.' },
    F3: { src: 'Unidad 3: la clorofila', t: 'La clorofila es el pigmento verde que está en las hojas y que captura la energía de la luz.' },
    F4: { src: 'Unidad 3: lo que produce', t: 'Como resultado, la planta produce glucosa, que usa como alimento, y libera oxígeno al aire.' }
  };

  /* ===== Utilidades ===== */
  const $ = id => root.querySelector('#' + id);
  const norm = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const toks = s => norm(s).split(/[^a-z0-9]+/).filter(Boolean);
  const tiene = (tk, kws) => kws.some(k => tk.some(t => k.length >= 5 ? t.startsWith(k) : t === k));
  function copia(txt, ids) {
    const r = ' ' + toks(txt).join(' ') + ' ';
    return ids.some(id => { const w = toks(FRAG[id].t); for (let i = 0; i + 6 <= w.length; i++) if (r.includes(' ' + w.slice(i, i + 6).join(' ') + ' ')) return true; return false; });
  }
  function marcas(lineas) {
    const ul = document.createElement('ul'); ul.className = 'marcas';
    lineas.forEach(l => { const li = document.createElement('li'); li.className = l.tipo; li.textContent = l.txt; ul.appendChild(li); });
    return ul;
  }
  function cita(id, texto) {
    const d = document.createElement('div'); d.className = 'cita';
    const p = document.createElement('p'); p.textContent = '«' + (texto || FRAG[id].t) + '»';
    const f = document.createElement('p'); f.className = 'fuente'; f.textContent = 'Del material de demostración. ' + FRAG[id].src;
    d.append(p, f); return d;
  }
  function parrafo(txt) { const p = document.createElement('p'); p.textContent = txt; return p; }

  /* ===== Pestaña Preguntas: guion de cada ciclo ===== */
  const SI = ['si', 'puede', 'podria', 'podra', 'vuelve', 'volveria', 'volver'];
  const PREG = [
    {
      principal: {
        q: 'Una planta pasa una semana en un cuarto sin luz. ¿Qué le pasa a su capacidad de fabricar alimento, y por qué?',
        alt: 'Dicho de otra forma: si a la planta le falta luz, ¿puede seguir fabricando su alimento? ¿Para qué usa la luz?',
        parts: [
          { kw: ['luz', 'luces', 'sol', 'solar'], ok: 'Nombraste la luz.', falta: '¿Qué le falta a la planta en ese cuarto?', hueco: 'En ese cuarto, a la planta le falta la ____.' },
          { kw: ['energ'], ok: 'La relacionaste con la energía.', falta: '¿Para qué usa la planta la luz? Piensa en qué le aporta.', hueco: 'La planta usa la luz para obtener ____.' }
        ],
        errores: [{ kw: ['tierra', 'suelo', 'abono', 'fertiliz', 'nutrient', 'mineral'], pregunta: 'Si la planta sacara su alimento de la tierra, ¿por qué dejaría de fabricarlo al quedarse sin luz?' }],
        pista: 'Fíjate en qué cambia dentro del cuarto y en qué le da eso a la planta.',
        opciones: { txt: ['La planta toma su alimento ya hecho de la tierra.', 'La planta usa la energía de la luz para fabricar su alimento.', 'La planta fabrica alimento igual, con o sin luz.'], ok: 1 },
        frase: 'transforman la energía de la luz en energía química',
        f: 'F1', idea: 'Sin luz, la planta no puede fabricar su alimento, porque usa la energía de la luz para hacerlo.'
      },
      comprobacion: {
        q: 'Ahora ponemos esa misma planta bajo una lámpara potente. ¿Podría volver a fabricar su alimento? ¿Por qué?',
        alt: 'Dicho de otra forma: si la lámpara le da luz, ¿la planta vuelve a fabricar alimento? ¿Qué le aporta la lámpara?',
        parts: [
          { kw: SI, neg: ['no', 'nunca', 'imposible'], ok: 'Dijiste que sí podría.', falta: '¿Podría o no podría?' },
          { kw: ['luz', 'energ', 'lampara', 'ilumin'], ok: 'Lo explicaste con la luz.', falta: '¿Por qué podría? ¿Qué le da la lámpara?' }
        ],
        errores: [{ kw: ['no', 'nunca', 'imposible'], sinKw: ['si', 'claro'], pregunta: 'Si lo que le faltaba era luz, ¿qué cambia cuando la lámpara se la da?' }],
        pista: 'Piensa en qué le faltaba antes y qué le da ahora la lámpara.',
        f: 'F1', idea: 'Sí podría: la lámpara le da luz, y con esa energía la planta vuelve a fabricar su alimento.'
      }
    },
    {
      principal: {
        q: 'Además de luz, ¿qué más necesita la planta para hacer la fotosíntesis, y de dónde lo saca?',
        alt: 'Dicho de otra forma: ¿qué otros ingredientes usa la planta? Uno viene del suelo y otro del aire.',
        parts: [
          { kw: ['agua'], ok: 'Nombraste el agua.', falta: 'Hay algo que la planta toma del suelo. ¿Qué es?', hueco: 'Por las raíces, la planta toma ____.' },
          { kw: ['dioxido', 'co2', 'carbono'], ok: 'Nombraste el dióxido de carbono.', falta: 'Vas bien. ¿Y qué toma del aire?', hueco: 'Del aire, por las hojas, la planta toma ____.' }
        ],
        errores: [
          { kw: ['oxigeno'], sinKw: ['dioxido', 'co2', 'carbono'], pregunta: 'Al final del proceso, la planta suelta un gas al aire. Si suelta oxígeno, ¿puede ser ese mismo gas el que toma para hacer la fotosíntesis?' },
          { kw: ['tierra', 'abono', 'fertiliz', 'nutrient', 'mineral'], sinKw: ['agua'], pregunta: 'De todo lo que hay en el suelo, ¿qué es lo que sube por las raíces y usa la planta en la fotosíntesis?' }
        ],
        pista: 'Piensa en lo que entra a la planta por abajo y en lo que entra por las hojas.',
        opciones: { txt: ['Agua por las raíces y dióxido de carbono por las hojas.', 'Oxígeno por las hojas y tierra por las raíces.', 'Solo agua, por las raíces.'], ok: 0 },
        frase: 'agua, que absorbe por las raíces, y dióxido de carbono, que toma del aire',
        f: 'F2', idea: 'Además de luz, la planta necesita agua, que toma por las raíces, y dióxido de carbono, que toma del aire por las hojas.'
      },
      comprobacion: {
        q: 'Imagina una planta con las hojas cubiertas de pintura, de modo que no les entra aire. ¿Qué ingrediente de la fotosíntesis le faltaría?',
        alt: 'Dicho de otra forma: si el aire no puede entrar por las hojas, ¿qué deja de recibir la planta?',
        parts: [{ kw: ['dioxido', 'co2', 'carbono'], ok: 'Identificaste el dióxido de carbono.', falta: '¿Qué toma la planta del aire?' }],
        errores: [
          { kw: ['oxigeno'], sinKw: ['dioxido', 'co2', 'carbono'], pregunta: '¿El oxígeno entra a la planta para la fotosíntesis o sale de ella al final?' },
          { kw: ['agua'], sinKw: ['dioxido', 'co2', 'carbono'], pregunta: '¿El agua entra por las hojas o por las raíces?' }
        ],
        pista: 'Piensa en qué entra por las hojas.',
        f: 'F2', idea: 'Le faltaría dióxido de carbono, porque la planta lo toma del aire a través de las hojas.'
      }
    },
    {
      principal: {
        q: 'Al final del proceso, ¿qué obtiene la planta y qué le devuelve al aire?',
        alt: 'Dicho de otra forma: la fotosíntesis produce dos cosas. Una se queda en la planta y otra sale al aire. ¿Cuáles son?',
        parts: [
          { kw: ['glucosa', 'azucar'], ok: 'Nombraste la glucosa.', falta: '¿Qué fabrica la planta para alimentarse? Tiene un nombre propio.', hueco: 'Para alimentarse, la planta produce ____.' },
          { kw: ['oxigeno'], ok: 'Nombraste el oxígeno.', falta: 'Vas bien. ¿Y qué sale de la planta hacia el aire?', hueco: 'Al aire, la planta libera ____.' }
        ],
        errores: [
          { kw: ['dioxido', 'co2', 'carbono'], sinKw: ['oxigeno'], pregunta: 'Si la planta toma dióxido de carbono para hacer la fotosíntesis, ¿tendría sentido que lo devolviera al aire como resultado?' },
          { kw: ['agua'], sinKw: ['glucosa', 'azucar'], pregunta: '¿El agua es algo que la planta obtiene al final o algo que usa al principio?' }
        ],
        pista: 'Piensa en lo que gana la planta y en lo que respiramos nosotros.',
        opciones: { txt: ['Produce agua y libera dióxido de carbono.', 'Produce glucosa y libera oxígeno.', 'Produce oxígeno y libera glucosa.'], ok: 1 },
        frase: 'la planta produce glucosa, que usa como alimento, y libera oxígeno',
        f: 'F4', idea: 'Al final, la planta obtiene glucosa, que usa como alimento, y libera oxígeno al aire.'
      },
      comprobacion: {
        q: '¿Por qué se dice que las plantas ayudan a que los animales podamos respirar?',
        alt: 'Dicho de otra forma: ¿qué gas necesitamos para respirar, y qué tiene que ver la planta con él?',
        parts: [
          { kw: ['oxigeno'], ok: 'Relacionaste las plantas con el oxígeno.', falta: '¿Qué gas necesitamos para respirar?' },
          { kw: ['liber', 'produc', 'suelt', 'solt', 'dan', 'da', 'gener', 'expuls', 'devuelv', 'fabric'], ok: 'Dijiste que la planta lo libera.', falta: '¿Y qué hace la planta con ese gas?' }
        ],
        errores: [{ kw: ['dioxido', 'co2', 'carbono'], sinKw: ['oxigeno'], pregunta: 'Nosotros exhalamos dióxido de carbono. ¿Es ese el gas que necesitamos para respirar?' }],
        pista: 'Piensa en lo que la planta le devuelve al aire.',
        f: 'F4', idea: 'Porque al hacer la fotosíntesis la planta libera oxígeno, que es lo que necesitamos para respirar.'
      }
    }
  ];
  const NIVELES = ['Dónde mirar', 'Elige la que se parece', 'Una frase del material', 'El material completo'];
  let st, ideaLi = null;

  const item = () => PREG[st.i][st.fase];
  const disponibles = it => [1, it.opciones ? 2 : 0, it.frase ? 3 : 0, 4].filter(Boolean);
  function nuevoEstado(i, fase) { return { i, fase, nivel: 0, intento: false, alt: false, vagas: 0, parciales: 0, mejor: 0, fallos: 0, splice: false, cerrado: false }; }

  function cargar() {
    const it = item();
    $('fase-txt').textContent = st.fase === 'principal' ? 'Pregunta' : 'Comprueba lo que entendiste con un caso nuevo';
    $('q-texto').textContent = it.q;
    $('q-alt').textContent = it.alt; $('q-alt').hidden = true; $('btn-reformular').hidden = false;
    $('respuesta').value = ''; $('respuesta').disabled = false;
    $('feedback').replaceChildren();
    $('caja-pista').hidden = true; $('caja-pista').replaceChildren();
    $('acciones').hidden = false; $('acciones-sig').hidden = true;
    $('btn-pista').disabled = false; $('btn-nose').disabled = false;
    $('prog-txt').textContent = 'Pregunta ' + (st.i + 1) + ' de ' + PREG.length;
    [...$('puntos').children].forEach((s, k) => { if (k === st.i) s.className = 'actual'; else if (k > st.i) s.className = ''; });
    pintarEscalera();
  }

  function pintarEscalera() {
    const disp = disponibles(item());
    [...$('escalera').children].forEach((li, k) => {
      const n = k + 1;
      li.classList.toggle('na', !disp.includes(n));
      li.classList.toggle('on', disp.includes(n) && n <= st.nivel);
    });
  }

  function mostrarAlt() { st.alt = true; $('q-alt').hidden = false; $('btn-reformular').hidden = true; }

  /* Escalera de Wood: sube solo al siguiente nivel disponible. */
  function subir() {
    const sig = disponibles(item()).find(n => n > st.nivel);
    if (!sig) { splice(); return 'splice'; }
    if (sig >= 3 && !st.intento) return 'sinIntento';
    st.nivel = sig; mostrarAyuda(); return 'ok';
  }

  function mostrarAyuda() {
    const it = item(), caja = $('caja-pista'); caja.replaceChildren();
    const h = document.createElement('h3'); h.textContent = 'Ayuda: ' + NIVELES[st.nivel - 1].toLowerCase(); caja.appendChild(h);
    if (st.nivel === 1) caja.appendChild(parrafo(it.pista));
    if (st.nivel === 2) {
      caja.appendChild(parrafo('¿Cuál de estas frases se parece más a lo que dice el material?'));
      const g = document.createElement('div'); g.className = 'opciones';
      it.opciones.txt.forEach((t, k) => {
        const b = document.createElement('button'); b.type = 'button'; b.className = 'opcion'; b.textContent = t;
        b.onclick = () => elegirOpcion(k, b, g); g.appendChild(b);
      });
      caja.appendChild(g);
    }
    if (st.nivel === 3) { caja.appendChild(cita(it.f, '…' + it.frase + '…')); caja.appendChild(parrafo('Con esta pista, vuelve a escribir tu respuesta.')); }
    if (st.nivel === 4) { caja.appendChild(cita(it.f)); caja.appendChild(parrafo('Léelo y escribe la respuesta con tus palabras, sin copiar.')); }
    caja.hidden = false; pintarEscalera();
  }

  function elegirOpcion(k, b, g) {
    const it = item(); st.intento = true;
    if (k === it.opciones.ok) {
      b.classList.add('bien'); [...g.children].forEach(x => x.disabled = true);
      $('caja-pista').appendChild(parrafo('Esa es. Ahora escríbelo con tus palabras en tu respuesta.'));
      $('respuesta').focus();
    } else {
      b.classList.add('mal'); b.disabled = true;
      const r = subir();
      feedback([{ tipo: 'falta', txt: 'Esa no es.' }, { tipo: 'info', txt: r === 'splice' ? 'Te dejé la idea completa abajo.' : 'Te dejé una ayuda más abajo.' }]);
    }
  }

  /* Último recurso: el tutor da la idea y el alumno la reformula. */
  function splice() {
    const it = item(); st.splice = true;
    const caja = $('caja-pista'); caja.replaceChildren();
    const h = document.createElement('h3'); h.textContent = 'La idea completa'; caja.appendChild(h);
    caja.appendChild(parrafo(it.idea));
    caja.appendChild(parrafo('Escríbela ahora con tus palabras. Si prefieres, puedes seguir y repasarla después.'));
    const b = document.createElement('button'); b.type = 'button'; b.className = 'btn'; b.style.marginTop = '10px';
    b.textContent = 'Seguir y repasarla después'; b.onclick = () => avanzar(true);
    caja.appendChild(b); caja.hidden = false;
    $('btn-pista').disabled = true; $('btn-nose').disabled = true;
  }

  function feedback(lineas, extra) {
    const fb = $('feedback'); fb.replaceChildren(); fb.appendChild(marcas(lineas)); if (extra) fb.appendChild(extra);
  }
  const avisoSubida = r => r === 'splice' ? 'Te dejé la idea completa abajo.' : 'Te dejé una ayuda más abajo.';

  /* Graesser, pasos 2 a 4: clasificar la respuesta y reaccionar según su calidad. */
  function responder() {
    const it = item(), txt = $('respuesta').value.trim();
    if (!txt) { feedback([{ tipo: 'info', txt: 'Escribe algo, aunque sea una idea suelta.' }]); $('respuesta').focus(); return; }
    if (/^no se($|[^a-z])/.test(norm(txt))) { noSe(); return; }
    if (copia(txt, [it.f])) { feedback([{ tipo: 'info', txt: 'Esa frase está copiada del material. Dila con tus palabras, como se la explicarías a un compañero.' }]); return; }
    st.intento = true;
    const tk = toks(txt), res = it.parts.map(p => tiene(tk, p.kw) && !(p.neg && tiene(tk, p.neg))), n = res.filter(Boolean).length;
    if (n === it.parts.length) { exito(txt); return; }
    const lineas = [];
    it.parts.forEach((p, k) => { if (res[k]) lineas.push({ tipo: 'ok', txt: p.ok }); });
    const err = (it.errores || []).find(e => tiene(tk, e.kw) && !(e.sinKw && tiene(tk, e.sinKw)));

    if (st.splice) { lineas.push({ tipo: 'falta', txt: err ? err.pregunta : 'Todavía falta algo. Usa la idea de abajo, con tus palabras.' }); feedback(lineas); return; }

    if (err) {
      lineas.push({ tipo: 'falta', txt: err.pregunta });
      st.fallos++;
      if (st.fallos >= 2) lineas.push({ tipo: 'info', txt: avisoSubida(subir()) });
    } else if (n > 0) {
      if (n > st.mejor) { st.mejor = n; st.parciales = 0; }
      const falta = it.parts[res.indexOf(false)];
      if (st.parciales === 0) lineas.push({ tipo: 'falta', txt: falta.falta });
      else if (st.parciales === 1 && falta.hueco) lineas.push({ tipo: 'falta', txt: 'Completa la idea: ' + falta.hueco });
      else { lineas.push({ tipo: 'falta', txt: falta.falta }); lineas.push({ tipo: 'info', txt: avisoSubida(subir()) }); }
      st.parciales++;
    } else {
      if (st.vagas === 0) lineas.push({ tipo: 'info', txt: 'Ajá. Sigue: cuéntame un poco más con tus palabras.' });
      else if (!st.alt) { mostrarAlt(); lineas.push({ tipo: 'info', txt: 'Te la pregunto de otra forma, arriba.' }); }
      else { lineas.push({ tipo: 'falta', txt: 'Todavía no aparece lo que buscamos.' }); lineas.push({ tipo: 'info', txt: avisoSubida(subir()) }); }
      st.vagas++;
    }
    feedback(lineas);
  }

  function noSe() {
    if (st.splice) { feedback([{ tipo: 'info', txt: 'Usa la idea de abajo y escríbela con tus palabras.' }]); return; }
    if (!st.alt) { mostrarAlt(); feedback([{ tipo: 'info', txt: 'Está bien no saberlo todavía. Te la pregunto de otra forma, arriba.' }]); return; }
    const r = subir();
    if (r === 'sinIntento') feedback([{ tipo: 'info', txt: 'Escribe una idea, aunque no estés seguro. Después te muestro el material.' }]);
    else feedback([{ tipo: 'info', txt: 'Está bien no saberlo todavía. ' + avisoSubida(r) }]);
  }

  function pedirAyuda() {
    const r = subir();
    if (r === 'sinIntento') { feedback([{ tipo: 'info', txt: 'Escribe primero un intento, aunque sea corto. Después te muestro el material.' }]); $('respuesta').focus(); }
  }

  /* Graesser, paso 3 positivo; el material cierra el ciclo. */
  function exito(txt) {
    const it = item(); st.cerrado = true;
    const lineas = it.parts.map(p => ({ tipo: 'ok', txt: p.ok }));
    $('respuesta').disabled = true; $('caja-pista').hidden = true;
    $('acciones').hidden = true; $('acciones-sig').hidden = false;
    if (st.fase === 'principal') {
      const t = parrafo('El material lo dice así:'); t.className = 'alt'; t.style.marginTop = '12px';
      const w = document.createElement('div'); w.append(t, cita(it.f));
      feedback(lineas, w);
      ideaLi = agregarIdea(txt, it.f, 'Falta comprobarla con un caso nuevo.');
      $('btn-siguiente').textContent = 'Comprobar con un caso nuevo';
    } else {
      lineas.push({ tipo: 'info', txt: 'Comprobado: pudiste usar la idea en un caso nuevo.' });
      feedback(lineas);
      if (ideaLi) ideaLi.querySelector('.fuente').textContent = FRAG[PREG[st.i].principal.f].src + '. Comprobada.';
      $('puntos').children[st.i].className = 'hecho';
      $('btn-siguiente').textContent = st.i < PREG.length - 1 ? 'Siguiente pregunta' : 'Escribir mi resumen';
    }
    $('btn-siguiente').focus();
  }

  function agregarIdea(txt, f, estado) {
    const ul = $('ideas'); const v = ul.querySelector('.vacio'); if (v) v.remove();
    const li = document.createElement('li'); li.textContent = '«' + txt + '»';
    const s = document.createElement('span'); s.className = 'fuente'; s.textContent = FRAG[f].src + '. ' + estado; li.appendChild(s);
    ul.appendChild(li); return li;
  }

  /* Graesser: siguiente pregunta del guion. */
  function avanzar(repaso) {
    if (repaso) {
      const it = item();
      if (st.fase === 'principal') agregarIdea(it.idea, it.f, 'Para repasar.');
      else if (ideaLi) ideaLi.querySelector('.fuente').textContent = FRAG[it.f].src + '. Para repasar.';
      $('puntos').children[st.i].className = 'repaso';
    }
    if (st.fase === 'principal' && !repaso) { st = nuevoEstado(st.i, 'comprobacion'); cargar(); $('q-texto').focus(); return; }
    if (st.i < PREG.length - 1) { st = nuevoEstado(st.i + 1, 'principal'); ideaLi = null; cargar(); $('q-texto').focus(); return; }
    $('tarjeta').hidden = true; $('ayuda').hidden = true; $('resumen').hidden = false;
    $('prog-txt').textContent = 'Tu resumen'; $('resumen-txt').focus();
  }

  $('btn-responder').onclick = responder;
  $('btn-siguiente').onclick = () => avanzar(false);
  $('btn-reformular').onclick = () => { mostrarAlt(); };
  $('btn-pista').onclick = pedirAyuda;
  $('btn-nose').onclick = noSe;
  $('respuesta').onkeydown = e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) responder(); };

  const RESUMEN = [
    { kw: ['luz', 'sol', 'solar', 'energ'], ok: 'Incluiste la luz como fuente de energía.', falta: '¿De dónde saca la energía la planta?' },
    { kw: ['agua', 'dioxido', 'co2', 'carbono'], ok: 'Incluiste lo que la planta toma para el proceso.', falta: '¿Qué ingredientes usa la planta?' },
    { kw: ['glucosa', 'azucar', 'alimento'], ok: 'Incluiste lo que la planta fabrica.', falta: '¿Qué fabrica la planta?' },
    { kw: ['oxigeno'], ok: 'Incluiste el oxígeno que libera.', falta: '¿Qué le devuelve la planta al aire?' }
  ];
  $('btn-resumen').onclick = () => {
    const txt = $('resumen-txt').value.trim(), fb = $('resumen-fb'); fb.replaceChildren();
    if (!txt) { fb.appendChild(marcas([{ tipo: 'info', txt: 'Escribe tu resumen, aunque sea corto.' }])); return; }
    if (copia(txt, Object.keys(FRAG))) { fb.appendChild(marcas([{ tipo: 'info', txt: 'Hay frases copiadas del material. Escríbelo con tus palabras.' }])); return; }
    const tk = toks(txt);
    const lineas = RESUMEN.map(p => tiene(tk, p.kw) ? { tipo: 'ok', txt: p.ok } : { tipo: 'falta', txt: p.falta });
    const completo = lineas.every(l => l.tipo === 'ok');
    if (completo) lineas.push({ tipo: 'info', txt: 'Tu resumen cubre las ideas principales. Ahora conecta esas ideas en el mapa.' });
    fb.appendChild(marcas(lineas)); $('btn-ir-mapa').hidden = !completo;
  };
  $('btn-ir-mapa').onclick = onMapa;

  /* ===== Pestaña Mapa (Novak y Cañas) ===== */
  const CON = {
    planta: { l: 'Planta' }, foto: { l: 'Fotosíntesis' }, luz: { l: 'Luz solar' }, agua: { l: 'Agua' },
    co2: { l: 'Dióxido de carbono' }, glucosa: { l: 'Glucosa' }, oxigeno: { l: 'Oxígeno' }, clorofila: { l: 'Clorofila' }, hojas: { l: 'Hojas' }
  };
  let rango = ['hojas', 'glucosa', 'luz', 'oxigeno', 'clorofila', 'agua', 'co2'];
  let L = {};
  const pos = c => L[c];
  /* Jerarquía de Novak: cada concepto baja un nivel por cada enlace que lo separa de «Planta». */
  function calcularLayout() {
    const u = [...usados()], adj = {};
    u.forEach(c => adj[c] = []);
    enlaces.forEach(l => { adj[l.a].push(l.b); adj[l.b].push(l.a); });
    const prof = { planta: 0 }, cola = ['planta'];
    while (cola.length) { const c = cola.shift(); adj[c].forEach(n => { if (prof[n] === undefined) { prof[n] = prof[c] + 1; cola.push(n); } }); }
    L = { planta: { x: 380, y: 42 }, foto: { x: 380, y: 132 } };
    const niveles = { 2: [], 3: [] };
    u.forEach(c => { if (c !== 'planta' && c !== 'foto') niveles[prof[c] !== undefined && prof[c] <= 2 ? 2 : 3].push(c); });
    [2, 3].forEach(nv => {
      const lista = niveles[nv];
      const bary = c => { const xs = adj[c].filter(n => L[n]).map(n => L[n].x); return xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 9999; };
      lista.sort((a, b) => (bary(a) - bary(b)) || (rango.indexOf(a) - rango.indexOf(b)));
      const ws = lista.map(ancho), suma = ws.reduce((a, b) => a + b, 0);
      let gap = 34;
      if (suma + gap * (lista.length - 1) > 744) gap = Math.max(6, (744 - suma) / Math.max(1, lista.length - 1));
      let x = (760 - (suma + gap * (lista.length - 1))) / 2;
      lista.forEach((c, k) => { L[c] = { x: x + ws[k] / 2, y: nv === 2 ? 242 : 352 }; x += ws[k] + gap; });
    });
  }
  const NECESITA = ['necesit', 'requier', 'usa', 'usan', 'utiliz', 'ocup', 'toma', 'depend', 'absorb', 'transform', 'aprovech', 'capt'];
  const PRODUCE = ['produc', 'gener', 'form', 'fabric', 'crea', 'da', 'obtien', 'result', 'almacen', 'liber', 'expuls', 'suelt', 'solt', 'devuelv', 'emit'];
  const PASIVA = ['se', 'es', 'son', 'result', 'sale', 'salen', 'provien', 'viene', 'producid', 'generad', 'formad', 'liberad', 'obtenid'];
  const REL = {
    'foto|luz': { de: 'foto', a: 'luz', v: NECESITA, rv: ['permit', 'impuls', 'activ', 'da', 'aport', 'hace', 'posibilit'], f: 'F2' },
    'agua|foto': { de: 'foto', a: 'agua', v: NECESITA, rv: ['permit', 'particip', 'aport', 'entra', 'sirv'], f: 'F2' },
    'co2|foto': { de: 'foto', a: 'co2', v: NECESITA, rv: ['permit', 'particip', 'aport', 'entra', 'sirv'], f: 'F2' },
    'foto|glucosa': { de: 'foto', a: 'glucosa', v: PRODUCE, rv: PASIVA, f: 'F4' },
    'foto|oxigeno': { de: 'foto', a: 'oxigeno', v: PRODUCE, rv: PASIVA, f: 'F4' },
    'clorofila|luz': { de: 'clorofila', a: 'luz', v: ['captur', 'capta', 'capt', 'absorb', 'atrap', 'recib', 'recog', 'toma'], rv: ['se', 'es', 'captad', 'absorbid', 'lleg', 'activ'], f: 'F3' },
    'clorofila|hojas': { de: 'clorofila', a: 'hojas', v: ['esta', 'estan', 'encuentr', 'ubic', 'vive', 'hay', 'pertenec'], rv: ['tiene', 'tienen', 'contien', 'posee', 'poseen', 'guard'], f: 'F3' },
    'co2|hojas': { de: 'co2', a: 'hojas', v: ['entra', 'ingres', 'pasa', 'atraviesa', 'traves', 'lleg'], rv: ['toma', 'absorb', 'captur', 'dejan', 'permit', 'recib'], f: 'F2' },
    'agua|planta': { de: 'planta', a: 'agua', v: ['absorb', 'toma', 'necesit', 'usa', 'requier'], rv: ['entra', 'sube', 'lleg', 'se', 'absorbid'], f: 'F2' },
    'co2|planta': { de: 'planta', a: 'co2', v: ['absorb', 'toma', 'necesit', 'usa', 'requier'], rv: ['entra', 'lleg', 'se', 'absorbid', 'tomad'], f: 'F2' },
    'luz|planta': { de: 'planta', a: 'luz', v: ['necesit', 'usa', 'capt', 'aprovech', 'requier', 'recib'], rv: ['aliment', 'da', 'aport', 'lleg', 'ilumin'], f: 'F2' },
    'glucosa|planta': { de: 'planta', a: 'glucosa', v: ['produc', 'fabric', 'gener', 'crea', 'form', 'usa', 'obtien'], rv: ['aliment', 'nutr', 'se', 'producid', 'fabricad'], f: 'F4' },
    'oxigeno|planta': { de: 'planta', a: 'oxigeno', v: ['liber', 'produc', 'expuls', 'solt', 'suelt', 'devuelv', 'gener', 'da'], rv: ['sal', 'sale', 'se', 'liberad', 'producid', 'provien'], f: 'F4' },
    'hojas|planta': { de: 'planta', a: 'hojas', v: ['tiene', 'posee', 'contien', 'usa'], rv: ['son', 'forman', 'pertenec', 'parte', 'estan'], f: 'F2' }
  };
  const clave = (a, b) => [a, b].sort().join('|');
  const coincide = (txt, v) => toks(txt).some(t => v.some(s => s.length <= 3 ? t === s : t.startsWith(s)));
  let etapa = 1;
  let enlaces = [{ a: 'planta', b: 'foto', e: 'realiza', estado: 'base', f: 'F1' }];

  function evaluarEnlace(a, b, e) {
    const r = REL[clave(a, b)];
    if (!r) return { estado: 'sin' };
    const directo = r.de === a;
    if (directo) return { estado: coincide(e, r.v) ? 'ok' : 'verbo', f: r.f };
    if (coincide(e, r.rv)) return { estado: 'ok', f: r.f };
    if (coincide(e, r.v)) return { estado: 'dir', f: r.f };
    return { estado: 'verbo', f: r.f };
  }

  function pintarOrden() {
    const ol = $('orden'); ol.replaceChildren();
    rango.forEach((c, k) => {
      const li = document.createElement('li');
      const s = document.createElement('span'); s.textContent = CON[c].l; li.appendChild(s);
      const up = document.createElement('button'); up.type = 'button'; up.textContent = '↑'; up.disabled = k === 0;
      up.setAttribute('aria-label', 'Subir ' + CON[c].l);
      up.onclick = () => { [rango[k - 1], rango[k]] = [rango[k], rango[k - 1]]; pintarTodoMapa(); ol.children[k - 1].querySelector('button:not(:disabled)').focus(); };
      const dn = document.createElement('button'); dn.type = 'button'; dn.textContent = '↓'; dn.disabled = k === rango.length - 1;
      dn.setAttribute('aria-label', 'Bajar ' + CON[c].l);
      dn.onclick = () => { [rango[k + 1], rango[k]] = [rango[k], rango[k + 1]]; pintarTodoMapa(); ol.children[k + 1].querySelector('button:not(:disabled)').focus(); };
      li.append(up, dn); ol.appendChild(li);
    });
  }

  function llenarSelects() {
    ['sel-a', 'sel-b'].forEach(id => {
      const s = $(id), prev = s.value; s.replaceChildren();
      const o0 = document.createElement('option'); o0.value = ''; o0.textContent = 'Elige un concepto'; s.appendChild(o0);
      ['planta', 'foto', ...rango].forEach(c => { const o = document.createElement('option'); o.value = c; o.textContent = CON[c].l; s.appendChild(o); });
      s.value = prev;
    });
  }

  function usados() { const u = new Set(['planta', 'foto']); enlaces.forEach(l => { u.add(l.a); u.add(l.b); }); return u; }

  function pintarPorUbicar() {
    const cont = $('por-ubicar'); cont.replaceChildren();
    const u = usados(), libres = rango.filter(c => !u.has(c));
    if (!libres.length) return;
    const t = document.createElement('span'); t.textContent = 'Por ubicar:'; cont.appendChild(t);
    libres.forEach(c => {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'chip'; b.textContent = CON[c].l;
      b.onclick = () => { if (!$('sel-a').value) $('sel-a').value = c; else $('sel-b').value = c; $('enlace').focus(); };
      cont.appendChild(b);
    });
  }

  const okN = () => enlaces.filter(l => l.estado === 'ok').length;
  const hayCruce = () => enlaces.some(l => l.estado === 'ok' && ![l.a, l.b].some(c => c === 'foto' || c === 'planta'));
  function actualizarEtapa() {
    if (etapa === 2 && okN() >= 3) etapa = 3;
    if (etapa === 3 && hayCruce()) etapa = 4;
  }

  function pintarPasos() {
    [...$('pasos').children].forEach((li, k) => {
      li.className = k + 1 < etapa ? 'hecho' : (k + 1 === etapa ? 'actual' : '');
      if (k + 1 === etapa) li.setAttribute('aria-current', 'step');
      else li.removeAttribute('aria-current');
    });
    const p = $('paso');
    p.textContent = [
      'Ordena los conceptos del más general al más específico. No hay un orden exacto: es tu punto de partida y lo puedes cambiar después.',
      'Elige dos conceptos y escribe cómo se relacionan con pocas palabras. Empieza por los más generales. Puedes dejar conceptos sin ubicar.',
      'Busca una conexión entre dos conceptos de ramas distintas, sin pasar por «Fotosíntesis».',
      'Revisa tu mapa: cambia el orden, quita lo que no te convenza y comprueba si responde la pregunta de enfoque. Un mapa nunca está terminado.'
    ][etapa - 1];
    $('bloque-orden').hidden = !(etapa === 1 || etapa === 4);
    $('acciones-orden').hidden = etapa !== 1;
    $('bloque-conectar').hidden = etapa === 1;
    $('conexiones').hidden = etapa === 1;
    $('bloque-revisar').hidden = etapa !== 4;
  }

  const NS = 'http://www.w3.org/2000/svg';
  function el(tag, attrs, padre) { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); if (padre) padre.appendChild(n); return n; }
  const ancho = c => CON[c].l.length * 8.2 + 28;
  function borde(desde, hacia) {
    const A = pos(desde), B = pos(hacia), hw = ancho(hacia) / 2 + 4, hh = 21, dx = A.x - B.x, dy = A.y - B.y;
    const t = Math.min(dx ? hw / Math.abs(dx) : Infinity, dy ? hh / Math.abs(dy) : Infinity);
    return { x: B.x + dx * t, y: B.y + dy * t };
  }

  function pintarMapa() {
    calcularLayout();
    const svg = $('svg');
    svg.replaceChildren();
    const conceptos = [...usados()];
    const mapaAmplio = conceptos.length > 4;
    svg.closest('.lienzo').classList.toggle('mapa-amplio', mapaAmplio);
    if (mapaAmplio) {
      svg.setAttribute('viewBox', '0 0 760 420');
    } else {
      const izquierda = Math.min(...conceptos.map(c => pos(c).x - ancho(c) / 2)) - 28;
      const derecha = Math.max(...conceptos.map(c => pos(c).x + ancho(c) / 2)) + 28;
      const abajo = Math.max(...conceptos.map(c => pos(c).y)) + 65;
      svg.setAttribute('viewBox', izquierda + ' 8 ' + (derecha - izquierda) + ' ' + (abajo - 8));
    }
    const defs = el('defs', {}, svg);
    ['ok', 'base', 'verbo', 'dir', 'sin'].forEach(s => {
      const m = el('marker', { id: 'pluma-flecha-' + s, class: 'm-' + s, viewBox: '0 0 10 10', refX: '9', refY: '5', markerWidth: '7', markerHeight: '7', orient: 'auto-start-reverse' }, defs);
      el('path', { d: 'M0 0L10 5L0 10z' }, m);
    });
    const gA = el('g', {}, svg), gN = el('g', {}, svg), gE = el('g', {}, svg);
    enlaces.forEach(l => {
      const A = pos(l.a), B = pos(l.b);
      let d, mx, my;
      if (Math.abs(A.y - B.y) < 10) {
        const dir = A.x < B.x ? 1 : -1, sa = { x: A.x + dir * (ancho(l.a) / 2), y: A.y }, sb = { x: B.x - dir * (ancho(l.b) / 2 + 4), y: B.y };
        const cy = A.y + 64; mx = (sa.x + sb.x) / 2; my = A.y + 34;
        d = 'M' + sa.x + ' ' + (sa.y + 8) + ' Q' + mx + ' ' + cy + ' ' + sb.x + ' ' + (sb.y + 8);
      } else {
        const p1 = borde(l.b, l.a), p2 = borde(l.a, l.b);
        d = 'M' + p1.x + ' ' + p1.y + ' L' + p2.x + ' ' + p2.y; mx = (p1.x + p2.x) / 2; my = (p1.y + p2.y) / 2;
      }
      el('path', { d, class: 'arista ' + l.estado, 'marker-end': 'url(#pluma-flecha-' + l.estado + ')' }, gA);
      const w = l.e.length * 6.8 + 14, g = el('g', { class: 'etq' }, gE);
      el('rect', { x: mx - w / 2, y: my - 11, width: w, height: 22, rx: 6 }, g);
      const t = el('text', { x: mx, y: my + 4, 'text-anchor': 'middle' }, g); t.textContent = l.e;
    });
    usados().forEach(c => {
      const P = pos(c), w = ancho(c);
      const g = el('g', { class: 'nodo' + (c === 'planta' || c === 'foto' ? ' base' : '') }, gN);
      el('rect', { x: P.x - w / 2, y: P.y - 17, width: w, height: 34, rx: 10 }, g);
      const t = el('text', { x: P.x, y: P.y + 5, 'text-anchor': 'middle' }, g); t.textContent = CON[c].l;
    });
  }

  const ESTADOS = { base: 'Punto de partida', ok: 'Respaldada por el material', verbo: 'Revisa cómo la nombras', dir: 'Revisa el orden de la frase', sin: 'Sin respaldo en el material' };
  function pintarLista() {
    const ul = $('lista-con'); ul.replaceChildren();
    enlaces.forEach((l, k) => {
      const li = document.createElement('li'), d = document.createElement('div');
      const frase = CON[l.a].l + ' ' + l.e + ' ' + CON[l.b].l;
      d.textContent = frase;
      const s = document.createElement('span'); s.className = 'estado'; s.textContent = ESTADOS[l.estado]; d.appendChild(s); li.appendChild(d);
      if (l.estado !== 'base') {
        const b = document.createElement('button'); b.type = 'button'; b.className = 'quitar'; b.textContent = 'Quitar';
        b.setAttribute('aria-label', 'Quitar ' + frase);
        b.onclick = () => { enlaces.splice(k, 1); $('mapa-msg').replaceChildren(); pintarTodoMapa(); };
        li.appendChild(b);
      }
      ul.appendChild(li);
    });
  }

  function pintarTodoMapa() { actualizarEtapa(); pintarPasos(); pintarOrden(); llenarSelects(); pintarPorUbicar(); pintarMapa(); pintarLista(); }
  function mensajeMapa(lineas, extra) { const m = $('mapa-msg'); m.replaceChildren(); m.appendChild(marcas(lineas)); if (extra) m.appendChild(extra); }

  $('btn-orden').onclick = () => { etapa = 2; pintarTodoMapa(); $('sel-a').focus(); mensajeMapa([{ tipo: 'info', txt: 'Listo. Usa ese orden como guía: conecta primero los más generales. El mapa pondrá arriba lo que esté más cerca de «Fotosíntesis».' }]); };

  $('btn-agregar').onclick = () => {
    const a = $('sel-a').value, b = $('sel-b').value, e = $('enlace').value.trim();
    if (!a || !b) return mensajeMapa([{ tipo: 'info', txt: 'Elige los dos conceptos.' }]);
    if (a === b) return mensajeMapa([{ tipo: 'info', txt: 'Elige dos conceptos distintos.' }]);
    if (!e) { $('enlace').focus(); return mensajeMapa([{ tipo: 'info', txt: 'Escribe cómo se relacionan; por ejemplo, un verbo como «produce».' }]); }
    if (e.length > 64 || toks(e).length > 5) { $('enlace').focus(); return mensajeMapa([{ tipo: 'info', txt: 'Usa pocas palabras para el enlace, como un verbo. Si necesitas una frase entera, quizá hay otro concepto en medio.' }]); }
    if (enlaces.some(l => clave(l.a, l.b) === clave(a, b))) return mensajeMapa([{ tipo: 'info', txt: 'Ya conectaste esos dos conceptos. Para cambiar el enlace, quita el anterior en la lista.' }]);
    const ev = evaluarEnlace(a, b, e);
    enlaces.push({ a, b, e, estado: ev.estado, f: ev.f || null });
    const antes = etapa;
    if (ev.estado === 'ok') mensajeMapa([{ tipo: 'ok', txt: 'El material respalda esta conexión.' }], cita(ev.f));
    else if (ev.estado === 'dir') mensajeMapa([{ tipo: 'falta', txt: '¿Quién hace qué? Estos conceptos se relacionan, pero la frase va al revés. Prueba invertir el orden.' }]);
    else if (ev.estado === 'verbo') mensajeMapa([{ tipo: 'falta', txt: 'Estos conceptos sí se relacionan en el material, pero revisa cómo lo dices. Quedó punteada hasta que la cambies.' }]);
    else mensajeMapa([{ tipo: 'falta', txt: 'El material de este curso no dice nada sobre esta relación. Quedó punteada y sin validar.' }]);
    $('enlace').value = ''; $('sel-b').value = '';
    pintarTodoMapa();
    if (etapa !== antes) $('mapa-msg').appendChild(marcas([{ tipo: 'info', txt: etapa === 3 ? 'Ya tienes un mapa preliminar. Siguiente paso: cruzar ramas.' : 'Cruzaste dos ramas. Ahora revisa tu mapa.' }]));
  };
  $('enlace').onkeydown = e => { if (e.key === 'Enter') $('btn-agregar').click(); };

  /* Novak: el mapa debe responder la pregunta de enfoque. */
  const COBERTURA = [
    { c: 'luz', ok: 'Dice de dónde saca la energía la planta.', falta: 'Todavía no dice de dónde saca la energía la planta.' },
    { c: 'agua', ok: 'Dice qué toma la planta del suelo.', falta: 'Todavía no dice qué toma la planta del suelo.' },
    { c: 'co2', ok: 'Dice qué toma la planta del aire.', falta: 'Todavía no dice qué toma la planta del aire.' },
    { c: 'glucosa', ok: 'Dice qué produce la planta para alimentarse.', falta: 'Todavía no dice qué produce la planta para alimentarse.' },
    { c: 'oxigeno', ok: 'Dice qué libera la planta al aire.', falta: 'Todavía no dice qué libera la planta al aire.' }
  ];
  $('btn-revisar').onclick = () => {
    const conectado = c => enlaces.some(l => l.estado === 'ok' && [l.a, l.b].includes(c) && [l.a, l.b].some(x => x === 'foto' || x === 'planta'));
    const lineas = COBERTURA.map(x => conectado(x.c) ? { tipo: 'ok', txt: x.ok } : { tipo: 'falta', txt: x.falta });
    const pend = enlaces.filter(l => ['verbo', 'dir', 'sin'].includes(l.estado)).length;
    if (pend) lineas.push({ tipo: 'falta', txt: 'Tienes ' + pend + (pend === 1 ? ' conexión punteada' : ' conexiones punteadas') + ' por revisar.' });
    if (lineas.every(l => l.tipo === 'ok')) lineas.push({ tipo: 'info', txt: 'Tu mapa responde la pregunta de enfoque. Aun así, puedes seguir mejorándolo.' });
    mensajeMapa(lineas);
  };

  st = nuevoEstado(0, 'principal');
  cargar();
  pintarTodoMapa();
}
