## 0.21.0

![Novidades da 0.21](novidades-0.21.0.png)

**Módulos novos** (começam escondidos: ligue pelo menu de módulos)
* **Clima e Vento**: bússola com o carro visto de cima e a seta do lado de onde o vento vem ("de frente", "da frente à direita"...), velocidade do vento, temperatura da pista em destaque, chuva, ar, umidade, borracha, céu e a barra de pista molhada (Seca → Encharcada). Dois visuais (**Clássico** vertical e **Barra** horizontal), bússola só com a seta ou com os pontos cardeais (iRacing), tamanho de 40% a 200%, opacidade do fundo e dos dados separadas, vento em km/h, m/s ou mph, e opções para mostrar ou não na garagem e no replay.
* **Freios**: temperatura de cada disco sobre o carro visto de cima (frio, ideal, quente, muito quente; faixa de aço ou carbono, automática pela classe), pressão em cada roda, Brake Bias, pedal com **ABS** e **LOCK**, e o **desempenho de cada freada** (velocidade de entrada → saída, G máximo, distância, tempo e quanto o ABS atuou), com a melhor da sessão em roxo e a lista das anteriores. O iRacing não publica a temperatura dos discos: lá aparece só a pressão.
* **Motor + Híbrido**: água, óleo, turbo (ou pressão do óleo), mapa do motor e avisos do jogo (água quente, pressão do óleo, superaquecimento...). Nos híbridos: bateria em %, **DEPLOY**/**REGEN** na hora, potência em kW, deploy restante na volta, modo/regen, temperatura do motor elétrico e o gráfico da bateria dos últimos 30 a 120 s.
* **Notas de pista**: escreva uma nota para cada curva (Config → **Notas de pista...**), salva por circuito. Quando você se aproxima, o módulo mostra a curva (C5), a distância e a nota; também a seguinte e a nota geral. As curvas seguem a numeração do Track Map.
* **Histórico de voltas**: todas as suas voltas da sessão com diferença para a sua melhor, setores, combustível gasto e velocidade máxima; melhor volta em verde (roxa se for a da classe), voltas de box marcadas, e em cima a melhor, a média, a consistência e a volta teórica.
* **Limitador de pit**: aparece nos boxes com a velocidade contra o limite (verde no ponto, vermelha acima), a barra até o limite, o tempo no pit lane e **"LIGUE O LIMITADOR!"** piscando se você entrar sem ele. O limite vem do iRacing; no LMU, escolha nas opções (50, 60, 80 ou 100 km/h).

**Link de OBS (Browser Source)**
* Config → **Link de OBS (Browser Source)...**: mostra o overlay no OBS sem capturar a tela. Link do **overlay inteiro** (cada módulo na posição da tela) ou de **um módulo só**, com fundo transparente, nítido com a escala do Windows, de 15 a 60 quadros por segundo. Opção **"aparece só no OBS"** (some da sua tela). Funciona só no próprio PC e só desenha enquanto o OBS estiver olhando.

**Standings e Relative**
* **Cabeçalho e rodapé personalizáveis** (aba nova **Cabeçalho e rodapé**): escolha os itens e a ordem — sessão, relógio, SOF, incidentes, volta, pilotos, temperaturas do ar e da pista, umidade, óleo, TC, ABS, Brake Bias, melhor e última volta, meu iRating, hora local, hora da pista, volta do líder, circuito e grip. O último item fica encostado na direita; o que o simulador não informa some sozinho.
* **Etiquetas por piloto no Standings** (opcional): bandeira quadriculada animada quando termina, bandeira preta, cronômetro roxo (melhor da sessão) e verde (melhor pessoal) e o tempo no pit, ao lado de cada linha, com 4 tamanhos.
* **Aviso de bandeira e de classe mais rápida no Relative** (opcional): faixa na borda do Relative (em cima, embaixo ou dos lados) com a bandeira (amarela, azul, vermelha, detritos com listras vermelhas, Safety Car/FCY no LMU...) e a classe mais rápida chegando por trás ("HYPER 0.9s · +1 LMP2"), com a borda colorida e a animação das bordas se juntando.

**Correções**
* **Quadrado vermelho do modo de edição**: agora fica colado no módulo (antes cobria a janela inteira, maior que o desenho). Puxar a borda ou o canto muda a escala mantendo a proporção do desenho, com o lado oposto parado; clicar na margem transparente só move.

## 0.20.4

**Correções**
* **Standings: o título "NRG" não aparece mais quando a primeira classe da lista não tem NRG.** Antes, numa corrida em que a primeira classe (por exemplo LMP2) não tem energia virtual, o título "NRG" ainda aparecia no cabeçalho, mesmo sem a coluna nela. Agora ele só aparece quando a primeira classe tem NRG; as classes que têm continuam com a coluna.

## 0.20.3

**Correções**
* **Spotter: a pílula de dentro agora entra e sai pelas pontas da cápsula.** Quando um carro se aproxima, a pílula aparece pela ponta de onde ele vem (por baixo se vem de trás, por cima se vem da frente), anda junto com ele e, quando ele passa e sai da lateral, ela sai pela outra ponta e a cápsula some. Antes ela ficava parada na ponta e só desaparecia com o fade. O resto do Spotter não mudou.
* **Spotter (Barra Clássica): a barra de dentro agora também entra e sai pelas pontas da moldura**, como a pílula da cápsula, em vez de ficar parada piscando. O visual não mudou, só ganhou a animação.

## 0.20.2

**Novidades**
* **Standings na corrida:** nova opção "Corrida: esconder as colunas de tempo até alguém completar uma volta" (desligada por padrão). Com ela ligada, as colunas de tempo só entram quando o primeiro piloto completa uma volta.

**Correções**
* **LMU: o overlay não aparece mais do nada na garagem depois que o treino ou a classificação acaba.** Quando a sessão termina e o seu carro está na garagem (tela do monitor), o overlay agora some e fica sumido, em vez de reaparecer e sumir sozinho enquanto o jogo troca de sessão. Se você voltar para a pista (volta de resfriamento), ele continua aparecendo. Na corrida nada muda: o resultado final fica na tela.
* **Standings (treino e classificação): os tempos agora aparecem assim que *qualquer* piloto faz um tempo de volta.** Antes as colunas de tempo (melhor, última, int, gap) só apareciam depois que *você* completava uma volta, mesmo com outros pilotos já com tempo. A opção agora se chama "Treino/Qualy: esconder as colunas de tempo até alguém fazer um tempo".
* **Standings: a coluna NRG só ocupa espaço nas classes que têm energia virtual.** As classes sem NRG (por exemplo LMP2 ao lado de Hypercar e GT3) terminam antes da coluna, e o fundo do módulo também fica mais estreito nelas (em degraus), sem o espaço vazio à direita. Vale quando a NRG é a última coluna (ordem padrão).

## 0.20.0

![Novidades da 0.20](novidades-0.20.0.png)

**Novidades**
* **Cores e destaque das linhas (Standings e Relative)**, na nova aba **Cores** da janela Config:
  * **Cor e intensidade da minha linha** (11 cores), e destaque opcional dos **rivais diretos** (carro da frente e de trás) com cor própria.
  * **Zebra** ligada/desligada e **opacidade do fundo** das linhas (0 a 100%).
  * **Cor de cada classe** (as 4 primeiras, numeradas pela mais rápida) no selo, na faixa e no número.
  * **Cor do texto e fundo por coluna**: nome, melhor volta, última volta, diferença e intervalo (Standings); nome e diferença (Relative).
  * **Tema das linhas**: escuro (padrão), claro ou alto contraste, e **modo daltônico** (azul/laranja no lugar de verde/vermelho).
* **Formato dos números e textos (Standings e Relative)**, na nova aba **Textos** da janela Config:
  * **Casas decimais da diferença** (automático, 1, 2 ou 3) e **sinal** (+/-) ligado ou só o número.
  * **Casas decimais do tempo de volta** (Standings): 1:23.456, 1:23.45 ou 1:23.4.
  * **Texto na linha do líder** (Standings): traço, LEAD, zero ou em branco.
  * **Nome do piloto**: normal, MAIÚSCULAS ou minúsculas; alinhado à esquerda, centralizado ou à direita; e **largura extra** da coluna do nome.
* **Voltas no Standings**, na nova aba **Voltas** da janela Config e em duas colunas novas (desligadas por padrão):
  * **Melhor volta recente**: a melhor entre as últimas 3, 5 ou 10 voltas de cada piloto.
  * **Variação do ritmo**: a última volta menos a de N voltas antes (verde = ficou mais rápido, vermelho = mais lento).
  * **Última volta colorida** (opcional): roxa quando é a melhor da classe, verde quando o piloto bateu a própria melhor.
  * **Melhor volta da classe**: pílula roxa (como sempre), só o texto roxo ou sem destaque.
* **Relative com mais personalização** (Config do Relative):
  * **Destaque de proximidade**: a linha do carro da frente e/ou de trás acende quando ele chega a menos de 0,5 a 5 s (limites separados, com cor própria); fica mais forte quanto mais perto.
  * **Cores de aproximação**: quem se aproxima e quem se afasta ganham cores diferentes, mais fortes conforme a velocidade.
  * **Aviso de classe mais rápida** chegando por trás, com a distância em metros.
  * **Cor do +1L / -1L** (carros uma volta à frente ou atrás) à escolha.
  * **Carros na garagem/fora da pista** (apagados) podem ser desligados; até **10 carros** à frente e atrás.
  * **Ordem das colunas** (número, nome, licença, iRating) e **altura extra das linhas**, sem mudar o tamanho do texto.
* **Colunas novas no Standings** (desligadas por padrão, em "Colunas"):
  * **Modelo do carro**, **paradas nos boxes**, **voltas no stint atual** e **posições ganhas/perdidas no último minuto**.
  * **Penalidades** e **pedido de parada** de cada piloto (LMU, que informa esses dados) e **integridade do seu carro** (dano por região, na cor do nível).
  * Opção de mostrar a **porcentagem de energia (NRG)** na cor do nível (verde, amarelo, vermelho).
  * Paradas e stint são contados pelo KerbHUD quando o jogo não informa; quem entra no meio da sessão começa a contar dali.
* **Estrutura do Standings** (nova aba **Estrutura** e novos grupos em **Colunas**):
  * **Favoritos**: escreva nomes (ou parte deles) e `#número` de carro separados por vírgula; esses pilotos ficam **sempre visíveis** (com "…" onde pula posições) e **destacados** com a cor escolhida.
  * **Linha em branco entre as classes** (multiclasse).
  * **Itens do cabeçalho**: escolha tempo, incidentes, volta, quantidade de pilotos e, opcionalmente, **SOF** e **temperatura do ar e da pista**.
  * **Colunas diferentes em treino, qualificação e corrida**: três conjuntos de colunas, trocados sozinhos conforme a sessão.
  * **Intervalo (Int) com ajustes próprios**: casas decimais, sinal e texto do líder separados da diferença (Gap).
* **Perfis automáticos** (Configurações > nova aba **Perfis automáticos**): o KerbHUD troca o layout sozinho conforme o **jogo, a pista e o carro**. Uma regra por linha, `jogo | pista | carro => layout` (campo vazio vale para qualquer um; pista e carro casam por pedaço do nome; vale a regra mais específica). A troca acontece uma vez, alguns segundos depois de entrar na sessão; trocar o layout na mão vale até a pista ou o carro mudar. Vem desligado.
* **Tamanho do volante** (Config do Inputs): 100%, 125% ou 150%. Nos tamanhos maiores o número de graus do volante não aparece (falta espaço).
* **Colunas novas alargam o Standings:** ligar uma coluna (no menu ou nas configurações) agora aumenta a largura da janela na hora, em vez de espremer ou cobrir as colunas que já estavam ligadas. Desligar encolhe de volta.
* **Visual compacto no Standings** (Config > Geral): colunas mais estreitas, o módulo fica menos largo.
* **Temperatura no rodapé do Relative:** da pista, do ar ou das duas. (No Standings continua em Estrutura > Itens do cabeçalho.)
* **Track Map:** número das curvas (calculado pela forma do traçado, a partir da linha de largada) e marca do início de cada setor (S2, S3...). Cada um liga e desliga nas opções do módulo.


## 0.19.7

**Correções**
* **LMU: a overlay não fica mais na tela nos menus.** Quando você sai da sessão ou está nos menus do jogo (que param de atualizar os dados), a overlay mostrava os últimos dados para sempre. Agora, após ~4 s sem atualização, ela entende que não há sessão e limpa/esconde (nos modos "Só na pista"/"Só na garagem"). Pausa de mais de 4 s também limpa a overlay até o jogo voltar.

## 0.19.6

**Novidades**
* **Standings: tempos só depois da sua primeira volta** (treino e classificação; opção "Treino/Qualy: tempos (melhor, última, int, gap) só depois da minha 1ª volta", **ligada por padrão**). Para quem deixa o Standings sempre visível, a lista aparece só com posição, número, nome, licença e iRating, e as colunas de tempo (melhor, última, int e gap) entram quando você completa uma volta. Na corrida, e para quem desligar a opção, nada muda. As colunas entram com uma animação (fade e deslize) quando você completa a volta. Se a janela for estreita, as colunas de tempo só aparecem se couberem.
* **Monitor da overlay também na janela principal** (menu Overlay, "Monitor da overlay"), além da bandeja.

## 0.19.5

**Novidades**
* **Escolher o monitor da overlay** (bandeja, "Monitor da overlay"). Leva todas as janelas para o monitor escolhido mantendo a disposição que você montou. O padrão é "Principal do Windows": a overlay acompanha o monitor que o Windows define como principal, mesmo se isso mudar.

**Correções**
* **iRacing: o grid não fica mais embaralhado depois da classificação.** Na corrida, enquanto os carros entram na pista (antes da largada e durante a volta de apresentação), o Standings e o Relative mostravam a ordem de quem já tinha entrado na pista, então sua posição pulava (P2, depois P3...) até todo mundo chegar ao grid. Agora, até a largada vale a ordem do grid, pelo resultado da classificação. Depois da largada volta a ordem ao vivo de sempre.

## 0.19.4

**Novidades**
* **iRating: ganho/perda animados** (Standings e Relative; opção "Animar o ganho/perda de iRating", ligada por padrão). Quando a projeção muda (ex.: +30 vira +42), o número rola até o valor novo e a pílula dá um pulso verde (subiu) ou vermelho (caiu).

**Correções**
* **iRacing: o resultado não muda mais quando a corrida termina e os pilotos saem.** Depois da bandeirada, quem ia para os boxes, garagem ou desconectava fazia o Standings e o Relative "se adaptarem" e as posições de quem estava atrás subirem. Agora, ao fim da corrida, vale a classificação oficial do jogo, e quem sai da pista ou da lista fica no lugar em que estava, com o status FIN e a linha apagada (60%).

## 0.19.3

**Novidades**
* **Standings: o status (PIT, OUT, GAR, DSQ, FIN) virou uma coluna própria.** Antes ele ficava preso ao lado do nome do piloto; agora aparece em Config, Standings, aba "Colunas" ("Status"), dá para ligar/desligar e mudar de lugar em "Ordem das colunas". Por padrão continua logo depois do nome, e layouts antigos mantêm essa posição.
* **iRating: visual do ganho/perda a escolher** (Config, Standings e Relative, "iRating: visual do ganho/perda"). "Setas" mantém o de sempre; "Pílula colorida" mostra o iRating numa pílula verde ou vermelha com o valor assinado (+36 / -50). No Relative compacto fica só o tom do fundo.
* **Standings: opção "Mostrar o SR (pontos da licença, ex.: A 2.2)"**, desligada por padrão. No Relative a opção do SR já existia.
* **Standings: opção "SOF de cada classe"**, desligada por padrão: mostra o SOF de cada classe no cabeçalho dela (iRacing).

## 0.19.2

**Novidades**
* **Logos e bandeiras na primeira abertura:** se faltarem, o KerbHUD pergunta uma vez se pode baixá-las (em segundo plano, sem sobrescrever nada seu). Quem já baixou ou já tem os arquivos não vê pergunta nenhuma, e quem responde "Agora não" não é perguntado de novo (dá para baixar pelo menu da bandeja).
* **Config do módulo mais fácil de usar:** no Standings, as colunas e a ordem delas ficam numa aba própria ("Colunas"), lado a lado, em vez de no fim de uma lista comprida. Em telas pequenas a janela ganha barra de rolagem e nunca passa do tamanho da tela. O Telemetria ganhou a aba "Canais" do mesmo jeito.

## 0.19.1

**Correções**
* **Standings (LMU): pilotos de partidas antigas não ficam mais na lista.** Ao ir para outra partida na mesma pista, quem estava na anterior (apagado, com a última volta) continuava aparecendo. Agora a lista é limpa quando o relógio da sessão volta no tempo ou quando nenhum dos rivais antigos está mais lá.
* **Nova opção em Config, Standings:** "Mostrar quem saiu da sessão (apagado, com a última volta)". Ligada (padrão) mantém o comportamento de sempre; desligada, quem sai do servidor some da lista na hora.
* **Relative: "Mostrar iRating" agora funciona.** A opção existia, mas não escondia nada; desmarcada, a pílula de iRating (com a variação ▲/▼) some de todas as linhas.
* **Relative: nova opção "Ajustar o painel à quantidade de pilotos".** Ligada (padrão, como sempre foi), o painel só tem as linhas dos carros que existem. Desligada, ele mantém o tamanho fixo (à frente + você + atrás) e o seu carro fica sempre na mesma linha, com os lugares sem carro em branco.
* **DigFlag (só iRacing): a bandeira azul agora tem a faixa amarela na diagonal, passando pelo meio**, como a do simulador. No LMU ela continua toda azul.
* **Relative: formato do nome** (Config, Relative, "Nome do piloto"): inteiro (Alex Emanuel), inicial no nome (A. Emanuel) ou inicial no sobrenome (Alex E.). Assim o nome não precisa ser cortado com "…" no visual compacto.
* **Relative: novo visual compacto/estreito** (Config, Relative: "Visual compacto"). A largura de projeto cai de 650 para 470: nomes cortados com "…", licença numa pílula só ("A 2.2"), iRating sem a variação e colunas mais juntas. Ao ligar, a janela estreita sozinha mantendo o tamanho do texto.

## 0.19.0

![Novidades da 0.19](novidades-0.19.0.png)

**Relative e Combustível mais personalizáveis**
* **Relative:** em Config, Relative, dá para esconder o **tempo de corrida**, a **volta (Lap)**, o **SR** e o **DR**. Sem tempo de corrida e sem volta, o rodapé inteiro some e o módulo fica mais baixo.
* **Combustível:** escolha as **linhas** (MÉD, ÚLT = última volta, ALVO = quanto precisa gastar por volta para chegar ao fim, MÁX, MÍN), as **colunas** (USO, VOLTAS, ABAST., FIM) e se as últimas voltas aparecem. O módulo se ajusta ao que ficar ligado. O padrão continua igual ao de antes.

**Novos módulos: Stint e Slip angle por roda**
* **Novo módulo SLIP ANGLE** (desligado por padrão): o slip de cada roda (FL/FR em cima, RL/RR embaixo) em barras animadas que crescem do centro para fora, com o valor atual em branco, o **pico** recente em laranja e uma marca vermelha na barra. Só o **Le Mans Ultimate** informa isso (estimado das velocidades do contato do pneu); no iRacing o módulo avisa que não há dado.
* **Novo módulo STINT** (desligado por padrão; ligue no menu de módulos): resume o trecho desde a última saída dos boxes: voltas, tempo, combustível gasto, média (sem voltas de box nem muito lentas), melhor volta e quanto os pneus desgastaram, a regularidade (±desvio das voltas boas ao lado da média) e uma tabela das últimas voltas (3, 5 ou 8, à escolha) com tempo, diferença para a melhor do stint, combustível e desgaste de pneu de cada volta. A volta de entrada/saída dos boxes aparece como PIT, com fundo avermelhado. Só usa o que o simulador informa; o que faltar aparece como "-".

**Track Map**
* **Track Map: linha amarela nos setores sob bandeira amarela** (LMU). O trecho do setor fica destacado em amarelo no traçado; o KerbHUD aprende onde cada setor começa pela mudança de setor do seu carro. O iRacing só informa os limites dos setores, não qual está amarelo, então lá nada é desenhado. Dá para desligar nas opções do Track Map.

**Inputs**
* **Inputs: luzes de economia de combustível (estimativa, desligadas por padrão).** Quando o combustível (ou a energia, no LMU) não chega ao fim no seu ritmo, o módulo Inputs mostra, em cima da velocidade, 5 luzes que enchem ao se aproximar do ponto onde levantar o pé antes da freada e acendem todas (verde, "LIFT≈") entre esse ponto e a freada. O ponto é **estimado** a partir da sua última volta limpa (zonas de freada depois de retas de acelerador cheio) e de quanto é preciso economizar por volta; só aparece depois de uma volta sem box. Ative em Opções do módulo Inputs.

**Standings mais personalizável**
* **Ordem das colunas:** em Config, Standings, "Ordem das colunas": escolha uma coluna e use Subir/Descer. A largura do módulo não muda.
* **Status da sessão:** mostre só o ícone (R, Q, P), só o nome (RACE, QUALIFY, PRACTICE) ou os dois.
* **Ganho/perda da última volta:** nova coluna opcional "Δ Last": quanto a última volta de cada carro ficou da melhor volta que ele tinha antes dela (verde = bateu a própria melhor, vermelho = ficou atrás). Sem a melhor volta anterior, fica "—". Por setor, no módulo Delta há a opção "Setores: mostrar quanto a última volta ficou atrás do melhor setor".
* **Pneus em letras:** em "Estilo do pneu" escolha "Letras" e a coluna mostra, por exemplo, MMMM (Medium nos quatro cantos) ou HHMM (frente Hard, trás Medium), cada letra na cor do composto. O jogo informa só frente e trás.
* **LMU, pneus:** quando o composto da frente e o de trás são diferentes, a coluna mostra os dois pneus lado a lado (desligável). O jogo informa só frente e trás, não cada roda.

**Standings:** nova opção **iRating: mostrar quanto está ganhando/perdendo (corrida)**: ▲/▼ com a variação projetada (estimativa) ao lado do iRating, como no Relative. Vem ligada nos layouts novos; quem já tinha layout salvo continua com ela desligada, para o módulo não mudar de tamanho (ligue em Config se quiser).

**Painel de indicadores (substitui o Status)**
* O módulo **Status** virou o **Indicadores**: blocos chapados e coloridos (texto centralizado em negrito, como nas placas de aviso) que acendem quando algo importa: **START** (luzes de largada no LMU; pronto/preparar/vai no iRacing; "GO" logo depois), **YELLOW** (com a distância e o lado do carro sob amarela mais próximo, ex.: "<250m" à esquerda, "230m>" à direita; só o LMU informa quais carros estão sob amarela), **BLUE**, **FINISH**, **PIT REQ**, **PIT STOP**, **SPEEDING** (nos boxes acima do limite, quando o jogo informa o limite: iRacing), **REPAIRS** (com o tempo de reparo), **LOW FUEL** e **TRAFFIC** (distância do carro à frente e quantos carros estão a até 5 s e 10 s). A bandeira **amarela** mostra há quantos segundos está de pé (como a azul); as faixas entram e saem com um fade suave, sem quadro de fundo, e a moldura vermelha abraça as faixas (arrastar muda só a escala).
* Mais detalhes: **PIT STOP** mostra o relógio de box (fica em destaque alguns segundos depois de sair), **LIMITER** (limitador dos boxes ligado, com a velocidade), **SPEEDING** com o maior excesso e o tempo acima do limite (limite manual em Config, para quando o jogo não informa), **DISQUALIFIED**, **BLUE** com a duração e a classe de quem vem atrás (estimativa), **YELLOW** também atrás ("-25m") com alcance à frente e atrás configurável, **TRAFFIC** ao sair dos boxes mostra em quanto tempo chega o carro que vem de trás e **LOW FUEL** com limite de voltas configurável.
* Escolha **só os acesos** (o painel some quando nada importa) ou **todos sempre visíveis** (apagados quando inativos), o máximo de faixas acesas e quais indicadores usar.
* Só acende com dado real: o que o jogo não informa nunca acende. A **versão** e a **conexão** agora aparecem na barra da janela principal.
* Em layouts já salvos o painel começa do tamanho que o Status tinha: aumente a janela se quiser ver todas as faixas.

**Novos módulos: Clima e Previsão do tempo**
* **Clima:** temperatura do **ar** e da **pista**, **chuva** agora e **pista seca** (%). Opção °C/°F.
* **Previsão do tempo** (módulo separado): agora + 4 horários, com ícone de céu, temperatura e chance de chuva.
* Só mostram o que o simulador informa. A **previsão** depende de o simulador publicá-la; hoje nenhum dos dois a publica na memória compartilhada, então fora do DEMO o módulo diz "Sem previsão publicada pelo simulador" em vez de inventar.
* Vêm ligados nos layouts novos (Corrida e Treino). Em layouts já salvos começam **escondidos**: ligue no menu da bandeja.

**Standings:** nova opção **SOF (força do grid) no rodapé** (iRacing; ligada por padrão): calculado com a fórmula do iRacing sobre os iRatings da sua classe.

**Slip angle**
* **Telemetria:** novo canal **Slip angle** (desligado por padrão; ligue em Config, Telemetria, Canais): gráfico de -20° a +20° e o valor ao lado.
* **Inputs:** opções **Mostrar o slip angle no gráfico** e **Mostrar o número do slip angle** (ambas desligadas por padrão).
* É o **ângulo do corpo do carro** (para onde o nariz aponta contra para onde o carro anda), calculado pela velocidade do carro; não é o slip de cada pneu, que os jogos não informam. Positivo = o carro anda para a direita do nariz. Parado, devagar ou de ré, não mostra valor ("-").

**Pneus e Car Damage**
* **A janela acompanha as opções:** ligar uma coluna do Standings (iRating, Δ Last...) ou trocar o visual do Car Damage/Pneus **expande a janela** na mesma escala do texto, em vez de esconder as últimas colunas (como NRG).
* **Pneus compactos:** em Config, Pneus, escolha o visual **Compacto**: grade 2x2 só com as temperaturas da **camada interna** do pneu (esquerda / centro / direita), no estilo do LMU. O módulo pode ficar bem menor. No iRacing, que não informa a camada interna, mostra a temperatura que ele informa. O padrão continua o visual completo.
* **Car Damage em texto ou figura:** em Config, Car Damage, escolha **Figura** (carro visto de cima, agora com **símbolos de suspensão** em cada roda) ou **Texto** (Aero / Body / Susp / Tyre, com letras grandes e janela própria, mais larga e baixa). O que o jogo não informa aparece como "n/a". Suspensão: o jogo só informa roda solta; Tyre: pneu furado.

## 0.18.0

![Novidades da 0.18](novidades-0.18.0.png)

**Radar** (novas opções em Config, Radar; tudo ligável e desligável)
* **Cor dos carros pela situação:** líder, mesma volta, voltas à frente, voltas atrás e carro no pit, em vez da cor da classe (o alerta de proximidade vira contorno). Opcional: o padrão continua pela classe.
* **Anéis de distância:** 1 (padrão), 3 ou nenhum, com a distância escrita em cada anel se quiser; cruz central e marcas de 45° opcionais; fundo do radar opcional.
* **Carros somem aos poucos na borda** do alcance, em vez de "pular" para dentro e para fora.
* **Carros girados como estão na pista (LMU):** cada carro é desenhado na direção real em que aponta. No iRacing o jogo não informa isso, então ficam retos.

**Delta de volta e setores** (novo módulo DELTA em Config)
* **Delta para a sua melhor volta:** número grande (verde = mais rápido, vermelho = mais lento) e barra com escala ±1/±2/±5 s. No iRacing usa o delta do próprio jogo quando ele é válido; no LMU (e quando o jogo não informa) é calculado a partir da sua melhor volta limpa gravada na sessão. Sem referência, mostra "sem referência", nunca um número inventado.
* **Tempos e setores:** atual, última e melhor volta; setores S1–S3 coloridos (verde = igual ou melhor que o seu melhor setor, amarelo = mais lento) e **melhor volta teórica** (soma dos melhores setores). Setores, barra e teórica são opcionais.

**Círculo de atrito e ritmo** (novos módulos em Config)
* **CÍRCULO DE ATRITO:** G lateral x G longitudinal (aceleração em cima, freada embaixo) com rastro dos últimos segundos, pico recente marcado e G total; alcance (1,5 a 4 G) e rastro configuráveis. Usa o G que o próprio jogo informa; sem G, não desenha nada.
* **RITMO:** última volta e média das últimas 3 ou 5 voltas do carro da frente e do de trás (na minha classe) comparadas com a minha, e quanto por volta a distância entre nós diminui (verde) ou aumenta (vermelho). Voltas de box ou muito lentas ficam fora da média.

**Estimativa de pit e economia de combustível** (novos módulos em Config)
* **ESTIMATIVA DE PIT:** mede cada parada sua na sessão (tempo nos boxes e a PERDA real em relação a andar na pista) e usa a média das últimas paradas como estimativa da próxima. Mostra também em que posição da classe você voltaria à pista (quem está atrás de você dentro da perda passa) e quanto abastecer. Antes da primeira parada só usa a perda digitada nas opções (0 = só o medido); sem isso fica "-".
* **ECONOMIA DE COMBUSTÍVEL:** quanto gastar por volta para chegar ao fim sem parar (nível / voltas até o fim + reserva), comparado com o seu consumo médio medido ("economize X% por volta"), e uma barra da volta atual: gasto até agora x o que o alvo permite. Funciona com a energia virtual no LMU. Sem o fim da corrida definido, não há alvo.

**Rivais** (novo módulo em Config)
* **RIVAIS:** os carros logo à frente e atrás de você (até 5 de cada lado, só da sua classe ou de todas) com posição, número, nome, diferença de tempo até você (negativa = à frente, positiva = atrás), última e melhor volta, quantas paradas nos boxes ele já fez e o pneu. As paradas são contadas pelo KerbHUD desde que ele começou a ver a sessão (o jogo não informa). Cada coluna pode ser ligada ou desligada; o que o jogo não informa fica em branco.

**Pneus no Standings**
* O pneu de cada linha agora é um **anel fino na cor do composto** (vermelho macio, amarelo médio, branco duro, azul chuva, verde intermediário), com o centro preto e sem letra, e um contorno escuro fino para continuar visível sobre a linha dourada do piloto. O estilo antigo (anel com a letra colorida) continua disponível em Config, Standings, "Estilo do pneu".

**Spotter em cápsula**
* O aviso de carro ao lado agora é uma **cápsula vertical com contorno laranja** e uma **pílula dentro que sobe e desce** conforme a posição do carro (em cima = à frente, embaixo = atrás), deslizando de forma suave; quando o carro sai, a cápsula some com fade. Com dois carros do mesmo lado aparecem duas pílulas. No LMU a pílula segue a posição real; no iRacing o jogo só diz que há carro ao lado, então a posição é estimada pela distância na pista do carro mais próximo (se houver carro dos dois lados ao mesmo tempo não dá para saber qual é qual e a pílula fica no meio). A barra antiga continua em Config, Spotter, "Estilo".
* **Spotter: janelas juntas ou separadas, distância e largura:** em Config, Spotter, a opção **"Janelas"** escolhe entre **juntas** (uma janela com os dois lados) e **separadas** (cada lado na sua janela, para mover e dimensionar cada um onde quiser; ao trocar, as janelas aproveitam a posição atual). Dá para ajustar a **distância entre as cápsulas** e a **largura da cápsula**. A **moldura vermelha agora abraça as cápsulas** e muda junto com essas opções; arrastar a borda ou o canto da moldura redimensiona **mantendo a proporção** (a moldura não estica mais só para um lado: o spotter inteiro cresce ou encolhe).

**Acelerador: picos só da própria linha**
* **Removida a marcação roxa** dos picos de redução de marcha (e o ponto branco que chegou a ser testado): o pico agora aparece apenas na própria linha do acelerador, no instante da redução. A linha ficou **mais grossa** para os picos finos aparecerem bem (opção "Espessura da linha do acelerador": fina, normal, grossa), no Inputs e na Telemetria. Além disso, a linha agora pode mostrar **o que o carro recebeu** (padrão) em vez de só o pedal: o **auto-blip** (a acelerada que o carro dá sozinho ao reduzir a marcha) passa a aparecer como pico na linha. A opção "Linha do acelerador mostra" volta ao pedal puro quando você quiser. No iRacing vem de `Throttle` e no LMU de `mFilteredThrottle`.

**Histórico de voltas e stints em CSV**
* **Cada volta que você completa é gravada em arquivo** (planilha CSV, abre direto no Excel) numa pasta por sessão em `dados/historico` (nome: data, hora, simulador, pista e sessão). `voltas.csv` traz volta, stint, tipo (normal, entrada no box, saída do box), tempo, setores, posição geral e na classe, combustível, consumo da volta, energia (LMU), pneu, carro e hora; `stints.csv` resume cada stint (voltas, duração, média, melhor, combustível final, consumo médio). O que o jogo não informa fica **em branco**, nunca inventado; o consumo de uma volta com reabastecimento também fica em branco. Os arquivos só são gravados na pasta de dados do próprio KerbHUD.
* Em português o CSV usa ponto e vírgula e vírgula decimal (abre certo no Excel brasileiro); em inglês, vírgula e ponto. Dá para desligar em Janela, "Salvar histórico de voltas e stints (CSV)", e abrir a pasta em Ferramentas, Abrir pasta (ou pela bandeja).
* **Delta: média das últimas 5 voltas** (voltas limpas, a partir de 2), opcional em Config, Delta.

**Primeira abertura**
* **Na primeira abertura o KerbHUD agora aparece num canto da tela** (esquerda, cerca de 38% da largura), com **todos os módulos da corrida já ligados, só que pequenos**, encaixados sem se sobrepor e deixando a maior parte da tela livre para o jogo. É só desligar em Config o que não quiser ou arrastar e redimensionar para aumentar. O layout Treino também foi reorganizado para não ter módulos um por cima do outro. Quem já tem layouts salvos não é afetado; "Restaurar layouts padrão" aplica a nova organização.

## 0.17.15.2 — Patch: hotfix

**Correções**
* **Inputs cortado em alguns monitores:** o tamanho do texto é fração da LARGURA do monitor e a altura da janela é fração da ALTURA, então em monitores de outra proporção (16:10, ultrawide, etc.) a janela ficava baixa demais e o conteúdo era cortado embaixo, e mudar a escala não resolvia. Agora a janela cresce sozinha até caber o conteúdo e, se ela for reduzida abaixo disso, o texto diminui em vez de cortar.
* **DigiFlag no Le Mans Ultimate:** a bandeira amarela ficava presa depois de outra bandeira (ex.: azul) e só voltava a amarela. O valor "normal" de cada setor agora se adapta continuamente (janela de 2 min) e uma mudança em todos os setores ao mesmo tempo não conta como amarela de setor.
* **Bandeira de fim de corrida (LMU):** passa a aparecer quando você cruza a linha de chegada e fica visível por 25 s (antes só dependia da fase da sessão, que muda tarde).

**Melhorias**
* **Overlays mais fluidas:** o temporizador da tela agora é preciso (antes irregular no Windows), o Windows passa a usar temporizador de 1 ms enquanto o KerbHUD está aberto, a tela espera menos pela thread de leitura do jogo e módulos que mudam devagar (Standings, Relative, Mapa, Pneus, Combustível, Danos) redesenham em ritmo próprio (10 a 20 vezes por segundo) em vez de todo quadro, deixando CPU para os rápidos (Inputs, Telemetria, Radar, DigiFlag). O padrão de "Atualização da tela" passa de 30 para 60 quadros/s (quem estava no padrão antigo é atualizado uma vez; a sua escolha depois disso é respeitada).

## 0.17.15.1 — Patch: hotfix

**Correções**
* **Picos do acelerador ao reduzir a marcha:** não apareciam no jogo. Agora a redução é reconhecida mesmo quando o jogo passa pelo neutro (embreagem) e a acelerada pode vir um pouco antes ou depois de a marcha engatar (ponta-calcanhar).
* **LED de RPM (Le Mans Ultimate):** o jogo não informa o RPM do shift light, então o KerbHUD **aprende o RPM de troca** pelas suas trocas de marcha para cima com o acelerador a fundo (usa o RPM máximo até aprender) e o LED enche até ele.

**Removido**
* A opção experimental de pneus ao vivo pelo `.ibt` (não funcionou no iRacing). Os pneus seguem mostrando a última leitura do pit.

## 0.17.15

**Novidades**
* **Picos do acelerador ao reduzir a marcha:** no gráfico do Inputs e na Telemetria, o trecho do acelerador logo depois de uma redução de marcha (a "ponta-calcanhar") fica **roxo**. Dá para desligar em Config → Inputs/Telemetria.

**Correções**
* **Int/Gap ao vivo (iRacing, corrida):** antes só atualizavam ao cruzar a linha de chegada. Agora são calculados a cada leitura pela posição de cada carro na pista e pelo tempo estimado até aquele ponto, sempre relativos à própria classe. Se o jogo não informar o tempo de volta da classe, o valor do jogo continua sendo usado.
* **LED de RPM (iRacing):** passam a usar os mesmos RPMs do shift light do carro no jogo (primeiro LED, último LED e quando pisca), em vez de uma aproximação. O Le Mans Ultimate não informa esses valores, então lá continua sendo uma aproximação.

## 0.17.14.2 — Patch: pneus no iRacing

**Correções**
* **Pneus (iRacing):** um diagnóstico real (Porsche 992 Cup, até 231 km/h) mostrou que o iRacing **não atualiza** a temperatura da carcaça, o desgaste nem a pressão com o carro na pista: os valores ficam congelados no que eram antes de sair do box. O KerbHUD agora percebe isso (valores idênticos por 8 s com o carro andando) e mostra **"ÚLTIMA LEITURA"** no título, em vez de passar o valor parado por dado de agora. Valores zerados também não contam mais como leitura (antes podiam aparecer como 0 °C/0%). Sem nenhuma leitura ainda, aparece "Sem leitura dos pneus ainda: o iRacing pode só informar no pit". Neste carro o iRacing não informa a pressão atual (só a pressão a frio da garagem), então ela aparece como "-".

**Por dentro**
* **Diagnóstico (iRacing):** a saída do `Diagnostico-iRacing.bat` agora inclui a linha `pneus_brutos` com os valores crus dos pneus que o iRacing envia (temperatura da carcaça e da superfície, desgaste, pressão) e se o carro está na pista ou no pit. Serve para investigar por que os pneus não aparecem em alguns casos. Não muda nada no overlay.

## 0.17.14.1 — Patch: correções

**Correções**
* **Sugerir melhoria:** o botão (janela principal, menu Ajuda e bandeja) abria a página do GitHub em vez do formulário do KerbHUD. Agora abre o formulário, que envia sem precisar de conta.

**Por dentro**
* Novo teste automático que impede métodos repetidos na interface, que foi o que causou esse erro.

## 0.17.14 — Sugestão sem conta e bandeira azul no DigiFlag

* **Sugerir melhoria, sem conta:** o botão agora abre uma janela do próprio KerbHUD (ideia, por quê, simulador e contato opcional) e envia ao criador pela internet. Antes de enviar, ela mostra o que vai ser mandado (só o texto, o simulador, a versão do KerbHUD e o contato se você preencher) e pede sua confirmação; nada do seu computador é enviado. Há um limite de uma sugestão por minuto. Se não houver internet, dá para copiar o texto ou abrir no GitHub (aí precisa de conta).
* **Inputs — ABS/TC:** quando o **ABS** atua, o painel pisca em **dourado** (moldura e fundo suave), a **barra e a linha do freio** ficam douradas; quando o **TC** atua, o mesmo acontece com a barra e a linha do acelerador. Na **Telemetria** a linha do freio (ABS) e a do acelerador (TC) também ficam douradas nos trechos em que atuaram. Dá para ligar/desligar em Config (ligado por padrão). O iRacing só informa o ABS; o TC vem do LMU.
* **Inputs — roda travando:** um **ponto azul** aparece fora das linhas (faixa no topo do gráfico e no alto da barra do freio) quando uma roda trava. Só no LMU: é **calculado** a partir do deslizamento do pneu (limiares *a confirmar no jogo*); o iRacing não informa isso. Opção para desligar em Config.
* **Inputs — volante:** nova opção "Volante": **Clássico, GT, Fórmula**, **Minha imagem** (PNG, JPG, WEBP ou BMP que você escolher) ou **Sem volante**. O KerbHUD não traz imagens de volantes de marcas; use a sua.
* **Fade ao aparecer e sumir:** em "Só na pista"/"Só na garagem" (e ao ligar/desligar módulos) os módulos agora aparecem e somem suavemente, em vez de pular.
* **DigiFlag:** mostra **só uma bandeira por vez**, sem pontinhos das outras. A azul tem prioridade sobre a amarela: com as duas ativas, o painel fica todo azul. (Antes aparecia a amarela com um ponto azul.)

## 0.17.13 — Sugestões de melhoria e aviso de atualização

* **Sugerir melhoria:** novo botão na janela principal e itens nos menus Ajuda e da bandeja. Abre a página de nova sugestão do projeto no GitHub, já com um modelo de texto (com a versão do KerbHUD); você escreve e envia pela sua conta do GitHub. O KerbHUD não envia nada sozinho.
* **Aviso de atualização mais visível:** quando há versão nova, aparece uma **faixa verde** no topo da janela principal ("Nova versão X disponível" com os botões "Ver novidades e atualizar" e "Agora não") e um item no topo do menu da bandeja. O balão da bandeja avisa uma vez por versão. "Agora não" esconde a faixa para aquela versão; uma versão mais nova avisa de novo.
* O KerbHUD agora reconfere a cada 6 horas (antes só ao abrir), já que fica dias aberto na bandeja. Nunca abre janelas sozinho: no meio de uma corrida isso tiraria o foco do jogo, e instalar continua sendo sempre ação sua.

## 0.17.12 — Pneus: temperatura em destaque

* **Pneus:** a temperatura agora é o destaque de cada pneu (número grande na cor da temperatura + as três zonas); o desgaste ficou menor, embaixo (antes o número grande de desgaste com barra parecia "carga").
* **iRacing:** a temperatura passa a vir primeiro da carcaça (que atualiza com o carro na pista); a de superfície só entra se a da carcaça não existir. *Ainda a confirmar no jogo.*
* **Diagnóstico (LMU):** agora mostra os valores crus dos pneus (temperatura das zonas, carcaça, camada interna, carga, pressão e temperatura ideal) para conferir exatamente o que o jogo envia.

## 0.17.11 — Standings em treino/qualy opcional e ajuste da barra do topo

* **Standings em Practice e Qualy:** nova opção "Treino/Qualy: esconder até alguém fazer um tempo" (Config do Standings; ligada por padrão, como era). Desligada, o Standings aparece desde o começo com **todos os pilotos** (quem ainda não fez tempo vem depois, com "—"), sem mensagem de espera.
* **Barra do topo:** com Cabeçalho L e Pilotos XS a barra invadia os títulos das colunas; agora ela encolhe sozinha só o necessário para caber.

## 0.17.10 — Tamanho do cabeçalho e dos pilotos no Standings

* **Standings — Tamanho do cabeçalho** (XS, S, M, L): muda a barra do topo (tempo, incidentes, volta, pilotos e os títulos das colunas). **Tamanho dos pilotos** (XS, S, M, L): muda as linhas dos pilotos e os cabeçalhos de classe. "S" é o tamanho de sempre. A barra do topo encolhe sozinha só o necessário para nunca invadir os títulos das colunas (por exemplo, Cabeçalho L com Pilotos XS).

## 0.17.9 — Escala pelo quadrado vermelho e novas opções do Standings

* **Escala sem scroll:** a roda do mouse não muda mais o tamanho. No modo de edição, **arraste o quadrado vermelho** (borda ou canto) no Standings e no Inputs: o texto e a janela mudam juntos, mantendo a proporção, e o lado oposto fica parado. Arrastar não tira mais linhas nem colunas; para isso use as opções de Linhas. Ctrl + roda continua sendo a transparência.
* **Standings — Linhas:** "Linhas do topo" (padrão 3) e "Linhas em volta de mim" (padrão 7): **você digita o número que quiser** (até 40). Mostra o topo da sua classe, um corte e a janela comigo no meio. Substitui o antigo teto de linhas.
* **Standings — Outras classes:** "carros do topo" e "carros perto de mim" (padrão 1 e 1), também digitados. **0 e 0 esconde as outras categorias** (e os cabeçalhos delas).
* **Standings — Fonte:** escolha qualquer fonte instalada no Windows ("Padrão" é a atual).
* O preset Broadcast ganhou contagens próprias. A altura da janela continua sendo o limite de linhas.

## 0.17.8 — Segundos no tempo da sessão

* **Tempo da sessão com segundos:** a barra do topo do Standings e do Relative agora mostra o total também com segundos (`00:20:07 / 00:45:00`, antes `00:45m`).

## 0.17.7 — Fabricante pela equipe no Le Mans Ultimate

* **Logo da fabricante no LMU:** o nome do carro no LMU cita só a equipe ("Proton Competition 2025 #99"). Agora o KerbHUD tem uma tabela própria de equipe/número → fabricante (conferida com a lista do TinyPedal), então os Hypercars e GTs aparecem com a marca certa, inclusive equipes que usam carros diferentes por classe.
* Corrigido: equipes cujo nome cita uma marca (ex.: "AF Corse", "Alpine Elf") em carros LMP2 eram mostradas como Ferrari/Alpine; LMP2 é sempre Oreca.
* Equipe fora da tabela continua sem logo (nada é inventado); ajuste no `brand_overrides.json` — suas regras sempre vencem.

## 0.17.6 — Revisão geral

* **O overlay não congela mais por um erro de leitura:** antes, qualquer erro inesperado ao ler o simulador parava a captura em silêncio até reiniciar o programa. Agora o erro é registrado, a leitura continua e, se ele não passar, o KerbHUD reconecta sozinho.
* **Log de erros:** novo arquivo `kerbhud.log` (Ajuda → Abrir arquivo de log) para você me mandar quando algo der errado.
* **Configurações à prova de erro:** um `settings.json` corrompido ou com valor inválido não impede mais de abrir (o arquivo ruim é guardado como `settings.json.bad`) e ele é gravado de forma segura.
* **iRacing:** um texto de sessão estranho não trava mais a leitura. **Atualizador:** espera o programa fechar com mais segurança, tenta de novo se um arquivo estiver em uso, não apaga nada se a cópia falhar e aguenta respostas estranhas do GitHub.
* Limpeza de código sem uso e mais testes.

## 0.17.5 — Posição ao vivo no iRacing

* **Standings e Relative em tempo real na corrida do iRacing:** a posição oficial do iRacing só muda quando o carro cruza a linha de chegada. Agora, na **corrida**, o KerbHUD calcula a ordem pela posição de cada carro na pista (voltas completas + parte da volta), então as ultrapassagens aparecem na hora.
* Dá para voltar à posição oficial em Config → Configurações → "iRacing: posição ao vivo na corrida".
* No treino e na classificação nada muda: lá a ordem é pela melhor volta, que só muda quando alguém completa uma volta.

## 0.17.4 — Track Map do iRacing

* **Track Map no iRacing sem "SEM POSIÇÃO DO CARRO":** o iRacing não publica a posição do carro, então o traçado agora é calculado por velocidade e direção. É só dar **uma volta completa**, de uma linha de largada até a próxima (o erro acumulado é corrigido pela própria volta). Os outros carros são colocados pela posição na volta.
* Se o desenho sair **espelhado** em relação ao mapa do iRacing, ligue "Espelhar o traçado" nas opções do Track Map (config do módulo).
* Mensagens novas no Track Map: "aguardando a linha de largada" e "volta descartada".

## 0.17.3 — Replay e Track Map no iRacing

* **"Só na pista" agora vale no replay:** no iRacing, o replay, a tela de resultado e o intervalo entre sessões não contam mais como pista (nem como garagem). Com "Só na pista" ou "Só na garagem" o overlay some nessas telas; só "Sempre" e o DEMO mostram.
* **Track Map grava em pistas com box na reta de largada** (como Navarra): o box agora ajuda a completar o traçado, em vez de impedir que ele ficasse pronto.
* **Aviso no Track Map** quando uma volta é descartada por não fechar, em vez de ficar parado no mesmo percentual.

## 0.17.2 — Pronto para o GitHub

* **Atualização sem configurar nada:** o KerbHUD já sabe onde buscar as versões novas (repositório oficial `Alezin-web/KerbHUD`). O campo *Repositório* em Config → Configurações → Atualização só precisa ser preenchido se você usar outro.
* **Novidades mais limpas:** a caixa "Nova versão disponível" mostra o texto só no seu idioma, sem marcação.
* **Página nova no GitHub:** README bilíngue (português primeiro) com imagens, atalhos e perguntas frequentes.

## 0.17.1 — Testes isolados

* Correção só nos testes automáticos: dois testes liam as pastas reais do SimOverlay no seu PC e falhavam. Nenhuma mudança no programa.

## 0.17.0 — Agora é KerbHUD

![KerbHUD](banner-0.17.0.png)

* **Novo nome e nova identidade:** o SimOverlay agora se chama **KerbHUD** — *kerb* é a zebra de pista, vermelha e branca. Novo **logo** (um K de cantos cortados sobre a zebra), ícone, banners e este painel com o visual do KerbHUD.
* **Guia de uso:** na **primeira abertura** (e em *Ajuda → Guia de uso*) o programa mostra como funciona a janela, o modo de edição e **todos os atalhos**, com um esquema ilustrado.
* **Suas coisas vêm junto:** as configurações e as pastas de dados (logos, bandeiras, layouts...) do SimOverlay são **copiadas** automaticamente para o KerbHUD na primeira execução, sem apagar nada. A pasta e o `.exe` agora se chamam KerbHUD.

## 0.16.0 — Visibilidade, idioma e barra de tarefas livre

* **"Só na pista" e "Só na garagem" agora valem de verdade:** o overlay só aparece quando o simulador está conectado e o piloto está de fato na pista (ou na garagem). Com o jogo fechado, nos menus ou sem carro, **só a opção "Sempre" mostra**. O **modo DEMO** aparece sempre, em qualquer regra.
* **Idioma:** Configurações → Geral → *Idioma* (Automático, Português ou English). Vale ao reiniciar. O README agora é bilíngue.
* **O overlay não cobre mais a barra de tarefas, a bandeja nem os menus:** enquanto você usa a barra de tarefas, um menu da bandeja ou o Iniciar, o overlay sai do "sempre no topo" e volta sozinho quando o foco retorna ao jogo.

## 0.15.1 — Ícone do KerbHUD

* O **ícone do KerbHUD** (o logo: um K sobre a zebra de pista) aparece na janela principal, nos diálogos e na **barra de tarefas** (antes ela mostraria o ícone do Python).
* O `.exe` também usa esse ícone.

## 0.15.0 — Atualização à vista e novidades

![Novidades](banner-0.15.0.png)

### Atualização
* **Barra de versão na tela inicial:** mostra a versão instalada e o botão **Verificar atualizações**. Quando há versão nova, a barra avisa e o botão vira **Baixar e instalar**.
* Depois de atualizar, o programa reinicia e mostra estas novidades.

### Novidades (este painel)
* Aparece na **primeira vez** que você abre a janela e **depois de cada atualização**, só com o que mudou desde a última vez que você viu.
* Para rever quando quiser: **Ajuda → Novidades**.

## 0.14.0 — Widgets, pasta dados e atualização

![Pasta de dados](pasta-dados.png)

### Interface
* **Aba Widgets:** cada módulo com liga/desliga, **Config** (opções do módulo, aplicadas na hora) e regra de visibilidade.
* Janela principal com menus; fechar a janela **minimiza para a bandeja**.

### Pastas
* `logos`, `flags`, `badges`, `layouts` e `tracks` agora ficam dentro de **`dados`**. O que você já tinha é **copiado** sozinho, sem apagar nada.

### Atualização
* **Ajuda → Verificar atualizações**: baixa do GitHub, confere o SHA-256 e instala, sem mexer na pasta `dados`.

## 0.13.0 — Janela principal

* Janela principal com abas **Módulos** e **Layouts** e rodapé de estado.
* Fechar = minimizar para a bandeja; **Sair** encerra de verdade.

## 0.12.0 — Configurações, atalhos e layouts

* Janela de **Configurações** (geral, atalhos, Le Mans Ultimate).
* Atalhos editáveis; novos: próximo/anterior layout e pular etapa do DEMO.
* Layouts: renomear, duplicar, exportar e importar.
* Arquivos para gerar o **.exe** (`Gerar-exe.bat`).
