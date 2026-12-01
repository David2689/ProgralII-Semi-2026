document.addEventListener("DOMContentLoaded", () => {
  const btnConvertir = document.getElementById('btnConvertir');
  const inputValor = document.getElementById('inputValor');
  const selectOrigen = document.getElementById('selectOrigen');
  const selectDestino = document.getElementById('selectDestino');
  const resDiv = document.getElementById('resultadoDiv');
  const errDiv = document.getElementById('errorDiv');
  const textoResultado = document.getElementById('textoResultado');
  const textoError = document.getElementById('textoError');

  btnConvertir.addEventListener('click', async () => {
    const valor = parseFloat(inputValor.value);
    const origen = selectOrigen.value;
    const destino = selectDestino.value;

    // Ocultar alertas previas
    resDiv.classList.add('d-none');
    errDiv.classList.add('d-none');

    if (isNaN(valor)) {
      errDiv.classList.remove('d-none');
      textoError.innerText = "Por favor, ingresa un número válido.";
      return;
    }

    try {
      const response = await fetch('/api/convert', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ valor: valor, origen: origen, destino: destino })
      });

      const data = await response.json();

      if (response.ok) {
        resDiv.classList.remove('d-none');
        textoResultado.innerText = `${valor} ${origen} = ${data.resultado} ${destino}`;
      } else {
        throw new Error(data.error || 'Error desconocido en el servidor');
      }
    } catch (error) {
      errDiv.classList.remove('d-none');
      textoError.innerText = "Error de conexión: " + error.message;
    }
  });
});