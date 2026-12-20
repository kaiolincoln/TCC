(() => {
  "use strict";

  const chat = document.getElementById("chat");
  const chatBox = document.getElementById("chat-box");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("user-input");
  const nivel = document.getElementById("nivel");
  const typing = document.getElementById("digitando");
  const avisoVoz = document.getElementById("aviso-voz");
  const btnEnviar = document.getElementById("button-enviar");
  const btnFalar = document.getElementById("button-falar");
  const btnOuvir = document.getElementById("button-ouvir");
  const btnReiniciar = document.getElementById("button-reiniciar");

  const { endpoint, resetEndpoint, loginUrl, voz } = chat.dataset;
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content ?? "";
  const saudacaoInicial = chatBox.firstElementChild.cloneNode(true);
  const Reconhecimento = window.SpeechRecognition || window.webkitSpeechRecognition;
  let aguardando = false;

  // Formatação segura: o texto nunca é interpretado como HTML; apenas
  // **negrito**, ~~tachado~~, `código` e links http(s) viram nós DOM.
  const TOKEN = /(\*\*[^*\n]+?\*\*|~~[^~\n]+?~~|`[^`\n]+`|\[[^\]\n]+\]\(https?:\/\/[^)\s]+\)|https?:\/\/[^\s)]+)/g;

  function criarLink(texto, href) {
    const link = document.createElement("a");
    link.href = href;
    link.textContent = texto;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  }

  function renderizarInline(destino, texto) {
    let ultimo = 0;
    for (const match of texto.matchAll(TOKEN)) {
      const token = match[0];
      if (match.index > ultimo) {
        destino.append(texto.slice(ultimo, match.index));
      }
      if (token.startsWith("**")) {
        const strong = document.createElement("strong");
        strong.className = "correcao";
        renderizarInline(strong, token.slice(2, -2));
        destino.append(strong);
      } else if (token.startsWith("~~")) {
        const del = document.createElement("del");
        del.className = "erro";
        renderizarInline(del, token.slice(2, -2));
        destino.append(del);
      } else if (token.startsWith("`")) {
        const code = document.createElement("code");
        code.textContent = token.slice(1, -1);
        destino.append(code);
      } else if (token.startsWith("[")) {
        const [, rotulo, href] = token.match(/^\[([^\]]+)\]\((.+)\)$/);
        destino.append(criarLink(rotulo, href));
      } else {
        destino.append(criarLink(token, token));
      }
      ultimo = match.index + token.length;
    }
    if (ultimo < texto.length) {
      destino.append(texto.slice(ultimo));
    }
  }

  function renderizarMarkdown(destino, texto) {
    texto.split("\n").forEach((linha, i) => {
      if (i > 0) destino.append("\n");
      const titulo = linha.match(/^#{1,6}\s+(.*)$/);
      if (titulo) {
        const strong = document.createElement("strong");
        renderizarInline(strong, titulo[1]);
        destino.append(strong);
        return;
      }
      renderizarInline(destino, linha.replace(/^(\s*)[-*]\s+/, "$1• "));
    });
  }

  function adicionarMensagem(texto, tipo) {
    const div = document.createElement("div");
    if (tipo === "bot") {
      div.className = "bot-message";
      renderizarMarkdown(div, texto);
    } else {
      div.className = tipo === "erro" ? "error-message" : "user-message";
      div.textContent = texto;
    }
    if (tipo === "erro") div.setAttribute("role", "alert");
    chatBox.append(div);
    chatBox.scrollTop = chatBox.scrollHeight;
  }

  function definirAguardando(valor) {
    aguardando = valor;
    typing.hidden = !valor;
    btnEnviar.disabled = valor;
    btnFalar.disabled = valor || !Reconhecimento;
    btnReiniciar.disabled = valor;
    if (valor) chatBox.scrollTop = chatBox.scrollHeight;
  }

  async function postJson(url, corpo) {
    const resposta = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRF-Token": csrfToken },
      body: JSON.stringify(corpo ?? {}),
    });
    if (resposta.status === 401) {
      window.location.assign(loginUrl);
      throw new Error("Sua sessão expirou. Redirecionando para o login...");
    }
    let dados = null;
    try {
      dados = await resposta.json();
    } catch {
      // resposta sem JSON (ex.: erro do proxy)
    }
    if (!resposta.ok || !dados || dados.ok === false) {
      throw new Error(dados?.error || `Erro ${resposta.status} ao falar com o servidor.`);
    }
    return dados;
  }

  async function enviarMensagem() {
    const mensagem = input.value.trim();
    if (!mensagem || aguardando) return;

    adicionarMensagem(mensagem, "user");
    input.value = "";
    ajustarAltura();
    definirAguardando(true);

    try {
      const dados = await postJson(endpoint, { mensagem, nivel: nivel.value });
      adicionarMensagem(dados.content, "bot");
      if (dados.progresso) atualizarProgresso(dados.progresso);
    } catch (erro) {
      const msg = erro instanceof TypeError ? "Não foi possível conectar ao servidor. Verifique sua conexão." : erro.message;
      adicionarMensagem(msg, "erro");
    } finally {
      definirAguardando(false);
      input.focus();
    }
  }

  async function reiniciarConversa() {
    if (aguardando) return;
    window.speechSynthesis?.cancel();
    try {
      await postJson(resetEndpoint);
      chatBox.replaceChildren(saudacaoInicial.cloneNode(true));
    } catch (erro) {
      adicionarMensagem(erro.message, "erro");
    }
    input.focus();
  }

  let temporizadorToast = null;

  function atualizarProgresso({ xp_ganho: xpGanho, xp_hoje: xpHoje, meta, meta_pct: metaPct, sequencia }) {
    document.getElementById("progresso-xp").textContent = xpHoje;
    document.getElementById("progresso-meta").textContent = meta;
    document.getElementById("progresso-sequencia").textContent = sequencia;
    document.getElementById("progresso-dias").textContent = sequencia === 1 ? "dia" : "dias";
    const barra = document.getElementById("progresso-barra");
    barra.style.width = `${metaPct}%`;
    barra.parentElement.setAttribute("aria-valuenow", metaPct);

    const toast = document.getElementById("xp-toast");
    const metaBatidaAgora = xpHoje >= meta && xpHoje - xpGanho < meta;
    toast.textContent = metaBatidaAgora ? `+${xpGanho} XP · Meta do dia batida!` : `+${xpGanho} XP`;
    toast.classList.remove("visivel");
    void toast.offsetWidth;
    toast.classList.add("visivel");
    clearTimeout(temporizadorToast);
    temporizadorToast = setTimeout(() => toast.classList.remove("visivel"), 2500);
  }

  function ajustarAltura() {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 160)}px`;
  }

  // Envio
  form.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviarMensagem();
  });

  input.addEventListener("keydown", (evento) => {
    if (evento.key === "Enter" && !evento.shiftKey && !evento.isComposing) {
      evento.preventDefault();
      form.requestSubmit();
    }
  });
  input.addEventListener("input", ajustarAltura);
  btnReiniciar.addEventListener("click", reiniciarConversa);

  // Reconhecimento de voz (Web Speech API nativa)
  let reconhecimentoAtivo = null;

  if (!Reconhecimento) {
    btnFalar.disabled = true;
    btnFalar.title = "Reconhecimento de voz não suportado neste navegador";
    avisoVoz.hidden = false;
  }

  btnFalar.addEventListener("click", () => {
    if (!Reconhecimento) return;
    if (reconhecimentoAtivo) {
      reconhecimentoAtivo.stop();
      return;
    }

    const reconhecimento = new Reconhecimento();
    reconhecimento.lang = voz;
    reconhecimento.interimResults = false;
    reconhecimento.maxAlternatives = 1;

    reconhecimento.addEventListener("start", () => {
      reconhecimentoAtivo = reconhecimento;
      btnFalar.textContent = "Ouvindo...";
      btnFalar.classList.add("listening");
    });
    reconhecimento.addEventListener("result", (evento) => {
      input.value = evento.results[0][0].transcript;
      form.requestSubmit();
    });
    reconhecimento.addEventListener("error", (evento) => {
      const mensagens = {
        "not-allowed": "Permissão de microfone negada. Libere o microfone nas configurações do navegador.",
        "no-speech": "Não ouvi nada. Tente falar novamente.",
        "audio-capture": "Nenhum microfone encontrado.",
        network: "Falha de rede no reconhecimento de voz.",
      };
      if (evento.error !== "aborted") {
        adicionarMensagem(mensagens[evento.error] || "Não foi possível reconhecer sua voz.", "erro");
      }
    });
    reconhecimento.addEventListener("end", () => {
      reconhecimentoAtivo = null;
      btnFalar.textContent = "Falar";
      btnFalar.classList.remove("listening");
    });

    reconhecimento.start();
  });

  // Leitura em voz alta da última resposta
  if (!("speechSynthesis" in window)) {
    btnOuvir.disabled = true;
    btnOuvir.title = "Síntese de voz não suportada neste navegador";
  }

  btnOuvir.addEventListener("click", () => {
    const synth = window.speechSynthesis;
    if (!synth) return;
    if (synth.speaking) {
      synth.cancel();
      return;
    }
    const respostas = chatBox.querySelectorAll(".bot-message");
    const texto = respostas[respostas.length - 1]?.textContent.trim();
    if (!texto) return;

    const fala = new SpeechSynthesisUtterance(texto);
    fala.lang = voz;
    const prefixo = voz.split("-")[0];
    const vozNativa = synth.getVoices().find((v) => v.lang === voz) || synth.getVoices().find((v) => v.lang.startsWith(prefixo));
    if (vozNativa) fala.voice = vozNativa;
    synth.speak(fala);
  });

  // Histórico salvo na sessão (ao recarregar a página)
  const historico = JSON.parse(document.getElementById("historico-inicial").textContent || "[]");
  historico.forEach(({ role, content }) => adicionarMensagem(content, role === "assistant" ? "bot" : "user"));
})();
