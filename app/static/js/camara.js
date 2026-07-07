/*
 * Captura de cámara en el navegador para la retroalimentación en tiempo
 * real de Adult-Trainer.
 *
 * ARQUITECTURA: getUserMedia() es la API estándar del navegador para
 * acceder a la cámara — funciona igual en Windows, Linux y macOS sin
 * depender de drivers o backends del sistema operativo, y sin que el
 * servidor (que puede correr en un contenedor Docker) necesite tocar
 * hardware de cámara. Cada frame se dibuja en un <canvas> oculto, se
 * codifica a JPEG en base64 y se envía al backend por WebSocket
 * (Flask-SocketIO). El backend responde con el frame ya anotado
 * (esqueleto, ángulos, contador) más las estadísticas del ejercicio.
 */
(function () {
  const video = document.getElementById("camaraLocal");
  const canvasEntrada = document.getElementById("canvasEntrada");
  const imagenSalida = document.getElementById("imagenProcesada");
  const selectorEjercicio = document.getElementById("selectorEjercicio");
  const botonIniciar = document.getElementById("botonIniciar");
  const botonDetener = document.getElementById("botonDetener");
  const contadorTexto = document.getElementById("contadorTexto");
  const anguloTexto = document.getElementById("anguloTexto");
  const estadoTexto = document.getElementById("estadoTexto");

  const FPS_ENVIO = 10; // limita cuántos frames por segundo se envían al backend
  const ctx = canvasEntrada.getContext("2d");

  let socket = null;
  let stream = null;
  let intervaloEnvio = null;
  let enviandoFrame = false;

  async function iniciar() {
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } });
    } catch (err) {
      estadoTexto.textContent = "No se pudo acceder a la cámara: " + err.message;
      return;
    }
    video.srcObject = stream;
    await video.play();

    canvasEntrada.width = video.videoWidth || 640;
    canvasEntrada.height = video.videoHeight || 480;

    socket = io();
    socket.on("connect", () => {
      estadoTexto.textContent = "Conectado. Iniciando sesión de ejercicio...";
      socket.emit("iniciar_sesion", { tipo_ejercicio: selectorEjercicio.value });
    });
    socket.on("sesion_lista", () => {
      estadoTexto.textContent = "Evaluando...";
      intervaloEnvio = setInterval(enviarFrame, 1000 / FPS_ENVIO);
    });
    socket.on("error_sesion", (data) => {
      estadoTexto.textContent = "Error: " + data.mensaje;
    });
    socket.on("frame_procesado", (data) => {
      enviandoFrame = false;
      imagenSalida.src = data.image;
      contadorTexto.textContent = data.count;
      if (data.detectado) {
        estadoTexto.textContent = "Persona detectada";
        anguloTexto.textContent = data.angulo_cadera ?? data.angulo_codo ?? "-";
      } else {
        estadoTexto.textContent = "No se detecta a la persona en cámara";
      }
    });
    socket.on("disconnect", () => {
      estadoTexto.textContent = "Desconectado";
    });

    botonIniciar.disabled = true;
    botonDetener.disabled = false;
    selectorEjercicio.disabled = true;
  }

  function enviarFrame() {
    if (enviandoFrame || !socket || !socket.connected) return;
    ctx.drawImage(video, 0, 0, canvasEntrada.width, canvasEntrada.height);
    const dataUrl = canvasEntrada.toDataURL("image/jpeg", 0.7);
    enviandoFrame = true;
    socket.emit("frame", { image: dataUrl });
  }

  function detener() {
    if (intervaloEnvio) clearInterval(intervaloEnvio);
    if (socket) socket.disconnect();
    if (stream) stream.getTracks().forEach((track) => track.stop());
    video.srcObject = null;
    botonIniciar.disabled = false;
    botonDetener.disabled = true;
    selectorEjercicio.disabled = false;
    estadoTexto.textContent = "Detenido";
  }

  botonIniciar.addEventListener("click", iniciar);
  botonDetener.addEventListener("click", detener);
  window.addEventListener("beforeunload", detener);
})();
