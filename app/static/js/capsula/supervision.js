/*
 * Sesion supervisada (HU-17): el kinesiologo conduce la MISMA capsula que hace la persona mayor sola, con el mismo
 * ejecutor (capsula/ejecutor.js), pero con los controles en su mano y con el detalle tecnico que a la persona no se
 * le muestra (angulos, estado de la deteccion y alertas). El resultado se guarda igual, marcado como «supervisado».
 */
(function () {
  "use strict";
  const K = window.Kinemira;
  const raiz = document.getElementById("supervision");
  const plan = JSON.parse(raiz.dataset.plan);
  const q = (sel) => raiz.querySelector(sel);

  const FASES = {
    inicial: "Sin empezar", video: "Mostrando el video", presentando: "Listo para empezar el ejercicio", ejecutando: "En curso",
    descansando: "Descansando", terminada: "Cápsula terminada", detenida: "Sesión detenida",
  };
  const ESTADOS = {
    sin_persona: "Sin persona en cuadro", validando_postura: "Validando la postura inicial", contando: "Contando",
    persona_perdida: "Se perdió el seguimiento",
  };

  const vista = {
    render(vm) {
      q("[data-campo=fase]").textContent = FASES[vm.fase] || vm.fase;
      const p = vm.paso;
      q("[data-campo=ejercicio]").textContent = p ? `Ejercicio ${vm.numero} de ${vm.total}: ${p.nombre}` : "";
      q("[data-campo=dosis]").textContent = p ? `${p.dosis_texto}${p.apoyo_texto ? " · " + p.apoyo_texto : ""}${p.tobillera_kg ? " · pesa " + p.tobillera_kg + " kg" : ""}` : "";
      q("[data-campo=serie]").textContent = p && p.series > 1 ? `Serie ${vm.serie} de ${p.series}` : "";
      const tipo = vm.sinCamara ? "declarado" : (p ? p.tipo : "");
      let medida = "";
      if (vm.fase === "ejecutando") {
        if (tipo === "camara") medida = `${vm.conteo} de ${vm.objetivo} repeticiones`;
        else if (tipo === "tiempo") medida = `${vm.segundosTiempo ?? 0} s restantes`;
        else medida = "Esperando que la persona termine";
      } else if (vm.fase === "descansando") {
        medida = `Descanso: ${vm.segundosDescanso ?? 0} s`;
      }
      q("[data-campo=medida]").textContent = medida;
      const hab = (nombre, si) => { const b = q(`[data-accion=${nombre}]`); if (b) b.disabled = !si; };
      hab("comenzar", vm.fase === "presentando");
      hab("saltar-video", vm.fase === "video");
      hab("termine", vm.fase === "ejecutando" && tipo === "declarado");
      hab("mas-tiempo", vm.fase === "descansando" && vm.puedeExtender);
      hab("saltar-paso", ["video", "presentando", "ejecutando", "descansando"].includes(vm.fase));
      hab("detener", !["terminada", "detenida", "inicial"].includes(vm.fase));
      q("[data-bloque=camara]").hidden = !(vm.fase === "ejecutando" && tipo === "camara");
    },
    // Detalle tecnico de cada cuadro: lo que la persona mayor no ve.
    alCuadro(d) {
      const angulo = d.angulo_cadera ?? d.angulo_codo ?? d.angulo_rodilla ?? d.angulo_principal;
      q("[data-campo=angulo]").textContent = typeof angulo === "number" ? `${angulo.toFixed(0)}°` : "—";
      q("[data-campo=estado-deteccion]").textContent = ESTADOS[d.estado_sesion] || (d.detectado ? "Detectado" : "Sin persona");
      const alertas = [];
      if (d.alerta_asimetria) alertas.push("Asimetría entre lados");
      if (d.movimiento_brusco) alertas.push("Movimiento brusco");
      if (d.repeticion_incompleta) alertas.push("Repetición incompleta");
      (d.errores_forma || []).filter((e) => e.alerta).forEach((e) => alertas.push(e.mensaje));
      q("[data-campo=alertas]").textContent = alertas.length ? alertas.join(" · ") : "Sin alertas";
    },
    // Lo que ve la persona mayor (y dice la voz), para que el profesional sepa que se le esta mostrando.
    mostrarCorreccion(texto) { q("[data-campo=correccion]").textContent = texto || "—"; },
    mostrarRefuerzo(texto) { q("[data-campo=refuerzo]").textContent = texto; },
    alConexion(lenta) { q("[data-campo=estado-deteccion]").textContent = lenta ? "Conexión lenta: la imagen llega con retraso" : "Conexión normal"; },
    error(texto) { const el = q("[data-campo=error]"); el.textContent = texto; el.hidden = false; },
    alTerminar(vm) { this.render({ ...vm, fase: "terminada" }); },
    alDetener(vm) { this.render({ ...vm, fase: "detenida" }); },
  };

  // Guia por voz (HU-18 a HU-22): el interruptor cambia en vivo, sin reiniciar ni perder el conteo, y queda guardado en la ficha.
  const interruptor = q("[data-accion=voz]");
  const voz = new K.Voz({ activa: interruptor.checked });
  const guia = new K.Guia({ frases: JSON.parse(raiz.dataset.frases), voz, vista });
  const alCuadroVista = vista.alCuadro.bind(vista);
  vista.alCuadro = (datos) => { alCuadroVista(datos); guia.alCuadro(datos); };
  vista.alIniciarSerie = () => guia.reiniciar();
  vista.alCerrarSerie = (resultado) => guia.alCerrarSerie(resultado);
  const alDetenerVista = vista.alDetener.bind(vista);
  vista.alDetener = (vm) => { guia.alCerrar(); alDetenerVista(vm); };
  interruptor.addEventListener("change", async () => {
    voz.activar(interruptor.checked);
    try {
      const r = await fetch(raiz.dataset.urlVoz, {
        method: "POST", headers: { "Content-Type": "application/json", "X-CSRFToken": document.querySelector('meta[name="csrf-token"]').content },
        body: JSON.stringify({ activa: interruptor.checked }),
      });
      if (!r.ok) throw new Error("voz");
    } catch (e) {
      vista.error("La voz cambió ahora, pero no pudimos guardar la preferencia.");
    }
  });
  raiz.addEventListener("click", () => voz.desbloquear(), { once: true });

  const transporte = new K.Transporte({ video: document.getElementById("camaraLocal"), canvas: document.getElementById("canvasEntrada"), io: window.io });
  const ejecutor = new K.Ejecutor({
    plan, modo: "supervisado", transporte, vista, urlToken: raiz.dataset.urlToken, urlPaso: raiz.dataset.urlPaso,
    csrf: document.querySelector('meta[name="csrf-token"]').content,
  });

  const acciones = {
    "empezar": () => ejecutor.empezar(), "comenzar": () => ejecutor.comenzar(), "saltar-video": () => ejecutor.saltarVideo(),
    "termine": () => ejecutor.termine(), "mas-tiempo": () => ejecutor.masTiempo(), "saltar-paso": () => ejecutor.saltarPaso(),
    "detener": () => ejecutor.detener(),
  };
  raiz.addEventListener("click", (ev) => {
    const boton = ev.target.closest("[data-accion]");
    if (boton && !boton.disabled && acciones[boton.dataset.accion]) acciones[boton.dataset.accion]();
  });
  const video = q("[data-campo=video]");
  if (video) video.addEventListener("ended", () => ejecutor.videoTerminado());
  document.addEventListener("visibilitychange", () => { if (!document.hidden) ejecutor.tick(); });
  window.addEventListener("pagehide", () => transporte.cerrarTodo());
  vista.render(ejecutor.vm);
})();
