# Feature Flags Service

**Navegação** · [Estado](#estado) · [Como executar](#como-executar) · [Endpoints](#endpoints) · [Código e estudo](docs/ENGENHARIA_REVERSA.md)

API Spring Boot para habilitar e desabilitar feature flags em memória. O padrão para flags desconhecidas é **false**.

## Mapa da arquitetura

<!-- mapa-arquitetura: referencia-2026-12-17 -->

O [controlador Spring](src/main/java/dev/juniordev/flags/FlagController.java) separa a leitura das operações administrativas. O estado fica em memória. A política de rollout usa uma chave estável para a avaliação gradual; não é um sorteio por requisição.

```mermaid
flowchart TD
  subgraph MAPA["Fluxo do projeto"]
    A("Cliente HTTP<br/>API de flags")
    B("Rotas de leitura e administração<br/>FlagController.java")
    C("Flags e configurações<br/>memória do processo")
    D("Inclusão gradual<br/>RolloutPolicy.java")
    E("Histórico de alterações<br/>FlagAuditLog.java")
    F("JAR local<br/>Maven package")
    F -->|"executa em loopback"| B
    A -->|"envia consulta ou alteração a"| B
    B -->|"lê e altera"| C
    B -->|"avalia inclusão com"| D
    B -->|"registra alterações em"| E
  end
  classDef card fill:#f1f3ff,stroke:#8b80ad,color:#222440
  classDef output fill:#e6f4ea,stroke:#82a993,color:#20362b
  class A,B,C,D card
  class E output
  style MAPA fill:#e4e8fb,stroke:#9b8cba,color:#232642
```

## Estado

**Versão executável local 0.1.0 para um único administrador.** API de
feature flags para desenvolvimento e experimentação local, com
receitas de recuperação manual e distribuição versionada. Não é um
serviço multiusuário, persistente ou pronto para exposição em produção.

## Como executar

Pré-requisitos: JDK 17 ou superior, Maven, Python 3 (para gerar o token
local) e curl (para os exemplos).

```bash
export FEATURE_FLAGS_ADMIN_TOKEN="$(python3 -c 'import secrets;print(secrets.token_urlsafe(40))')"
mvn spring-boot:run
```

Por padrão, o serviço escuta somente em `127.0.0.1:8080`.

### Candidato executável local

Com JDK 17 e Maven, a partir de um checkout limpo:

```bash
mvn -B -ntp package
export FEATURE_FLAGS_ADMIN_TOKEN="$(python3 -c 'import secrets;print(secrets.token_urlsafe(40))')"
java -jar target/feature-flags-service-0.1.0.jar
```

O JAR Spring Boot inclui as dependências de execução e a licença MIT do
projeto; mantenha os avisos das dependências (arquivos dentro dos JARs em
BOOT-INF/lib) e revise suas condições antes de redistribuir. Não inclui
flags, dados de usuário ou token administrativo. A primeira compilação
pode precisar baixar dependências Maven; executar o JAR não exige Maven ou
rede externa. Rode em pasta privada usando o endereço de loopback padrão.
O CI compara dois builds da mesma versão e testa o JAR extraído do
processo de construção em uma pasta isolada, incluindo backup e recuperação
após reiniciar; isso não certifica reprodução entre sistemas/toolchains
diferentes. Nenhuma publicação comercial é feita automaticamente.

### Inventário de distribuição e retorno de versão

Gere um inventário básico de auditoria a partir do JAR que realmente será distribuído (não é o pacote completo de redistribuição):

```bash
python3 scripts/inventory-runtime.py target/feature-flags-service-0.1.0.jar runtime-notices.zip
```

Para preparar o conjunto completo de distribuição, siga o [comando estrito e as condições aplicáveis](docs/runtime-notices/SOURCES.md#montar-inventário-para-distribuição-local), incluindo os dois TARs de fontes.

O ZIP auxiliar registra SHA-256 do JAR e de cada biblioteca em
`BOOT-INF/lib`, coordenadas Maven quando presentes no próprio arquivo,
textos de licença/avisos originais e `SHA256SUMS`. Não inclui flags, token,
logs nem código executável; pode incluir arquivos-fonte de terceiros. O inventário não substitui os avisos internos
do JAR; preserve-os junto ao binário. A ausência de texto de licença em
uma biblioteca exige revisão (`review-required`), e a presença do texto
não certifica o direito de redistribuição. O ZIP pode incluir complementos verificados de JSpecify, SnakeYAML,
Logback e Spring Boot loader. A opção `--check-runtime-lock` exige os
34 hashes auditados e inclui os schemas editáveis do Tomcat;
`--check-loader` verifica as classes de bootstrap fora dos JARs aninhados
e preserva seus avisos. `--logback-source` e `--jakarta-source`
incluem as árvores-fonte correspondentes exatas (EPL-2.0).
O CI verifica os dois arquivos-fonte, a identidade do loader e os JARs sem publicar artefatos; veja as
[origens, condições e limites de redistribuição](docs/runtime-notices/SOURCES.md). Consulte também
`mvn dependency:list -DincludeScope=runtime` para identificar dependências
sem metadados Maven internos e audite as versões exatas antes da entrega.
A compilação fixa Tomcat 11.0.30 e SnakeYAML 2.7; o CI confere as versões dos JARs de execução, não apenas o POM. Consulte [avisos Tomcat](https://tomcat.apache.org/security-11.html#Fixed_in_Apache_Tomcat_11.0.30) e [histórico SnakeYAML](https://github.com/snakeyaml/snakeyaml/blob/master/src/changes/changes.xml). A atualização não certifica ausência de outras vulnerabilidades.
O CI verifica CRC, integridade e dois inventários idênticos a partir de
dois builds idênticos da mesma versão, sem publicar nenhum artefato.

Antes de atualizar, exporte e valide todas as partes do snapshot e
preserve o JAR anterior com seus avisos. Pare o processo local, execute
a versão nova em uma pasta privada, restaure as partes em um catálogo
vazio e confira as configurações. Caso precise retornar, pare o processo
novo, execute o JAR anterior e importe o snapshot previamente validado,
sem misturar revisões. Nunca trate o histórico de auditoria em memória como
backup persistente. O token administrativo deve ser fornecido novamente
pelo ambiente. Confira o [histórico de versões](CHANGELOG.md).

## Endpoints

| Método | Rota | Autenticação | Comportamento |
| --- | --- | --- | --- |
| GET | `/api/flags/{nome}` | Não | Lê uma flag; flags inexistentes retornam `enabled: false`. |
| GET | `/api/flags` | `X-Admin-Token` | Lista somente flags explicitamente configuradas, ordenadas por nome. |
| PUT | `/api/flags/{nome}` | `X-Admin-Token` | Define `{"enabled": true/false}`. |
| DELETE | `/api/flags/{nome}` | `X-Admin-Token` | Remove a configuração; a flag volta ao padrão `false`. Retorna HTTP 204. |
| PUT | `/api/flags/{nome}/rollout` | `X-Admin-Token` | Define `{"percentage": 0..100}` para uma flag já criada. |
| GET | `/api/flags/{nome}/rollout` | `X-Admin-Token` | Lê o percentual configurado (padrão 100). |
| GET | `/api/flags/{nome}/evaluate?subject=...` | Não | Avalia se a flag está habilitada para um identificador estável de sujeito (1 a 256 caracteres). |
| POST | `/api/flags/evaluate` | Não | Avalia até 100 flags nomeadas para um único sujeito. |
| POST | `/api/flags/bulk` | `X-Admin-Token` | Configura de 1 a 100 flags em lote, sem perder seus percentuais de rollout. |

As rotas administrativas exigem token de pelo menos 32 caracteres, definido em `FEATURE_FLAGS_ADMIN_TOKEN`. Sem configuração válida, retornam HTTP 503; token ausente ou incorreto retorna HTTP 401.

Exemplo de uso:

```bash
curl -s http://127.0.0.1:8080/api/flags/minha.flag
curl -s -X PUT http://127.0.0.1:8080/api/flags/minha.flag \
  -H "X-Admin-Token: $FEATURE_FLAGS_ADMIN_TOKEN" \
  -H "Content-Type: application/json" -d '{"enabled":true}'
curl -s http://127.0.0.1:8080/api/flags \
  -H "X-Admin-Token: $FEATURE_FLAGS_ADMIN_TOKEN"
curl -i -X DELETE http://127.0.0.1:8080/api/flags/minha.flag \
  -H "X-Admin-Token: $FEATURE_FLAGS_ADMIN_TOKEN"
```

## Rollout gradual e determinístico

Depois de criar a flag com `PUT /api/flags/{nome}`, configure uma liberação parcial:

```bash
curl -s -X PUT http://127.0.0.1:8080/api/flags/minha.flag/rollout \
  -H "X-Admin-Token: $FEATURE_FLAGS_ADMIN_TOKEN" \
  -H "Content-Type: application/json" -d '{"percentage":25}'
curl -s 'http://127.0.0.1:8080/api/flags/minha.flag/evaluate?subject=cliente-123'
```

O mesmo par `nome + subject` sempre cai no mesmo grupo por hash SHA-256. `percentage: 0` desliga o acesso de todos; `100` inclui todos **se** a flag estiver ligada. O booleano principal é um *kill switch*: quando `enabled: false`, a avaliação sempre é falsa. `GET /api/flags/{nome}` continua retornando apenas esse booleano principal, sem calcular o percentual. Os métodos `PUT` e `POST /bulk` preservam um percentual já configurado. `DELETE` descarta também o percentual da flag.

Percentuais devem ser números inteiros de 0 a 100, inclusive. Valores
decimais como `25.9` retornam HTTP 400, sem truncar nem aplicar a alteração,
tanto na configuração direta quanto nos snapshots. O JSON deve usar booleanos
reais (`true`, `false`) e inteiros reais (`25`, não `"25"`); valores como
`1` no campo `enabled` ou `"true"` são rejeitados com HTTP 400.
Documentos JSON concatenados também são recusados, sem alterações parciais.

Este algoritmo é para distribuição gradual de funcionalidades, **não** para autenticação, autorização, dados sensíveis ou autorização de pagamentos. O campo `subject` deve ser um identificador pseudônimo e estável, não CPF, e-mail ou outro dado pessoal. A leitura da avaliação não registra identificadores e o serviço permanece restrito a `localhost`.

## Testes

```bash
mvn -B test
```

O GitHub Actions executa testes em pushes e pull requests, incluindo casos de autenticação, inventário e exclusão de flags.

## Segurança e limitações

O token administrativo não deve ser versionado nem colocado em logs. Apesar de o serviço estar restrito a localhost, **o endpoint público de leitura não deve ser exposto na internet** sem autenticação e TLS adequados. As flags e o histórico de alterações são armazenados somente em memória; não há autorização multiusuário nem persistência, e os dados são perdidos ao reiniciar. Uma única listagem, avaliação em lote ou matriz observa uma configuração consistente.
O registro em memória tem limite de 10.000 flags para conter crescimento
acidental; uma operação que criaria nomes além desse limite retorna HTTP
409 sem alterar flags, auditoria ou revisão. Atualizações de nomes
existentes e exclusões continuam disponíveis; validação e prévia de
snapshot também verificam o limite. Backups com mais de 500 flags devem
usar páginas e revisão consistente. Esse limite não é uma garantia de
proteção contra todo consumo de recursos.

### Medição local reproduzível

```bash
python3 scripts/benchmark-package.py target/feature-flags-service-0.1.0.jar
```

O benchmark usa 100, 1.000 e 10.000 flags fictícias em processo Java isolado
com heap de 128–512 MiB. Mede inicialização, escrita em lotes de 100,
leitura, listagem, avaliação de 1.000 decisões (rollout de 50%) e uma página
de snapshot. Cada leitura usa 3 aquecimentos e 30 amostras seriais, com p50,
p95 pelo método nearest-rank e máximo em milissegundos, incluindo
HTTP loopback e decodificação JSON. O CI registra medidas do JAR real na
saída do job. Não é teste de carga concorrente, SLA ou garantia para outras
máquinas. Não utiliza dados, tokens ou serviços externos.

## Evolução planejada

Adicionar banco de dados, histórico de auditoria, clientes SDK e autenticação por usuário.

---

Projeto de Engenharia de Software mantido na conta [juniordev830](https://github.com/juniordev830).


## Backup e promoção de configurações

O serviço oferece snapshots versionados (versão 1) para transportar configurações
entre ambientes, mantendo o controle de acesso administrativo.

| Método | Rota | Comportamento |
| --- | --- | --- |
| GET | `/api/flags/snapshot` | Exporta as flags explicitamente configuradas, incluindo `enabled` e `rolloutPercentage`. |
| GET | `/api/flags/snapshot/page` | Exporta até 500 flags por página, em partes no formato de importação. |
| POST | `/api/flags/snapshot/validate` | Valida o snapshot e lista as flags que seriam atualizadas, sem gravar. |
| POST | `/api/flags/snapshot/preview` | Compara os valores atuais e propostos sem aplicar alterações. |
| POST | `/api/flags/snapshot/import` | Mescla as configurações validadas com as existentes. Não remove flags omitidas. |

Todas as rotas de snapshot exigem `X-Admin-Token`. O formato é:

```json
{
  "version": 1,
  "flags": {
    "checkout.v2": {"enabled": true, "rolloutPercentage": 25},
    "search.experiment": {"enabled": false, "rolloutPercentage": 100}
  }
}
```

Fluxo recomendado: exporte a configuração de origem, revise o arquivo,
envie-o para `/snapshot/validate` ou para `/snapshot/preview` e somente
depois para `/snapshot/import`. A prévia lista apenas os nomes propostos,
em ordem, com `action` (`create`, `update` ou `unchanged`), `before` e
`after`. Ela não altera o catálogo, não gera evento e não reserva esse
estado para uma importação posterior.
A prévia também retorna `summary` com as contagens `created`, `updated` e
`unchanged`, sempre presentes, inclusive quando forem zero.

Para confirmar só o estado que foi revisado, copie o cabeçalho
`X-Snapshot-Revision` da resposta da prévia e envie-o com o mesmo JSON ao
importador. Se uma operação administrativa registrou uma mutação desde a
prévia, a importação retorna HTTP 412 sem alterar flags ou auditoria; gere
uma nova prévia. A revisão é opaca, por processo, e não vincula o corpo do
pedido. Sem esse cabeçalho, os importadores atuais continuam funcionando.

Veja a [especificação](docs/specs/001-previa-snapshot.md). Um snapshot inválido é recusado integralmente,
sem modificar flags. Chaves JSON repetidas em um mesmo objeto, mesmo dentro
de um snapshot ou de uma atualização em lote, resultam em HTTP 400 em vez de
sobrescrever silenciosamente o valor anterior.
A importação aceita até 500 flags. Se um catálogo vazio exportar `"flags": {}`,
o mesmo documento pode ser validado, pré-visualizado e importado. Nesse caso,
a importação não muda configurações nem gera evento; `flags` ausente ou nulo
continua inválido. Os nomes devem obedecer ao padrão da API, e percentuais
precisam estar entre 0 e 100.

### Backup com mais de 500 flags

1. Na origem, consulte `GET /api/flags/snapshot/page` sem parâmetros e
   guarde o JSON e o cabeçalho `X-Snapshot-Revision`. Cada JSON já está no
   formato de importação, com até 500 flags ordenadas pelo nome.
2. Se a resposta trouxer `X-Snapshot-Next-After`, envie esse valor como
   `?after=...` e repita o mesmo `X-Snapshot-Revision` no cabeçalho da próxima
   requisição. A página sem cursor é a última. Se a origem mudar ou reiniciar,
   a continuação retorna HTTP 412: descarte as partes dessa tentativa e
   recomece. Não misture partes de exportações diferentes.
3. Reúna e valide todas as partes com `/snapshot/validate` no destino antes
   de escrever qualquer uma. Para reproduzir exatamente a origem, use um
   destino vazio: a importação preserva flags que não aparecem nas partes.
4. Importe cada parte separadamente. Para proteger a revisão do destino,
   faça uma prévia nova de cada parte imediatamente antes de importá-la,
   usando somente a revisão retornada pelo **destino** nessa prévia. Não
   reutilize a revisão da origem, nem a da parte anterior, para importar.

Cada importação valida e grava **uma parte** de forma atômica, não o
backup inteiro. Se uma parte falhar, as anteriores continuam gravadas.
Use um destino sem alterações concorrentes durante a restauração e confira
as flags ao terminar. A exportação sem paginação continua disponível, mas
se tiver mais de 500 entradas não será aceitada como uma única importação.

**Importante:** a importação é um *merge*, não uma restauração destrutiva.
Ela valida todos os itens antes de escrever. Cada atualização em lote ou por
snapshot fica visível de uma vez para as leituras no mesmo processo. Isso não
sincroniza várias instâncias, e os dados em memória são perdidos ao reiniciar.
Não use feature flags para decisões de autorização ou controle de acesso.

O endpoint `POST /api/flags/bulk` aceita de 1 a 100 alterações por requisição,
para limitar a carga acidental.


## Avaliação em lote para um sujeito

No servidor local de teste, configure duas flags fictícias numa só requisição.
A consulta seguinte avalia **somente** os nomes informados, inclusive uma flag
que nunca foi criada. Flags novas usam rollout de 100%; flags já existentes
mantêm o percentual anterior. Execute em uma instância de teste recém-iniciada
para obter o resultado mostrado.

```bash
curl -fsS -X POST http://127.0.0.1:8080/api/flags/bulk \
  -H "X-Admin-Token: $FEATURE_FLAGS_ADMIN_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"demo.checkout":true,"demo.search":false}'
printf '\n'
curl -fsS -X POST http://127.0.0.1:8080/api/flags/evaluate \
  -H 'Content-Type: application/json' \
  -d '{"subject":"teste-123","names":["demo.checkout","demo.search","demo.ausente"]}'
printf '\n'
```

Na segunda chamada, espere
`{"demo.ausente":false,"demo.checkout":true,"demo.search":false}`.
Use a matriz abaixo quando precisar comparar mais de um sujeito.

## Avaliação de coortes em matriz

`POST /api/flags/evaluate/matrix` avalia várias flags para vários
identificadores de sujeitos numa única chamada, sem revelar o inventário
completo de configurações. Não requer token administrativo, assim como a
avaliação pública individual.

```json
{
  "subjects": ["customer-1", "customer-2"],
  "names": ["checkout.v2", "search.experiment"]
}
```

A resposta é um objeto com os identificadores dos sujeitos como chaves,
cada um contendo o mapa de flags solicitadas e decisões booleanas.
Flags desconhecidas retornam `false`. Os resultados são determinísticos
para o mesmo par de flag/sujeito e configuração.

A API rejeita sujeitos ou nomes repetidos, identificadores vazios e nomes
inválidos. Limites: 50 sujeitos, 100 flags e 1.000 decisões por requisição.
Não envie dados pessoais ou segredos como identificadores de sujeitos.


## Histórico administrativo de alterações

O serviço mantém um **histórico de auditoria volátil**, em memória, das
alterações administrativas bem-sucedidas. As operações registradas são
`update`, `delete`, `bulk-update`, `rollout-update` e
`snapshot-import`. Leituras, avaliações públicas, validações prévias
e requisições rejeitadas não geram eventos.

| Método | Rota | Autenticação | Descrição |
| --- | --- | --- | --- |
| GET | `/api/flags/audit?after=0&limit=50` | `X-Admin-Token` | Consulta eventos por cursor crescente. |
| GET | `/api/flags/audit/{id}` | `X-Admin-Token` | Consulta um evento retido pelo identificador. |

Exemplo de consulta:

```bash
curl -s 'http://127.0.0.1:8080/api/flags/audit?after=0&limit=20' \
  -H "X-Admin-Token: $FEATURE_FLAGS_ADMIN_TOKEN"
```

Cada evento contém `id`, `occurredAt` (UTC), `operation`,
`affected` (número de flags distintas) e `sampleNames` (até 12 nomes,
ordenados). A página retorna `events`, `nextAfter`, `hasMore` e
`oldestAvailable`. Para continuar a leitura, envie `nextAfter` como
`after`. O parâmetro `limit` aceita de 1 a 100; `after` deve ser
um inteiro não negativo. O campo `oldestAvailable` permite detectar
lacunas quando eventos antigos já foram descartados. Cada página também
inclui `journalId`, um UUID da instância do histórico. Guarde-o junto com
`nextAfter`. Se ele mudar, descarte o cursor antigo e consulte novamente
com `after=0`. O ID não muda quando registros antigos saem da retenção e não
recupera o histórico do processo anterior.

**Privacidade e limites:** o histórico nunca armazena token administrativo,
identificador de sujeito, percentual, payload ou valor da flag. Os nomes
das flags são visíveis somente ao administrador e não devem conter dados
pessoais. Apenas os **256 eventos mais recentes** são mantidos; reiniciar
o processo apaga todo o histórico. Dentro da mesma instância, as atualizações e
seus eventos de auditoria seguem a mesma ordem.
Esse recurso auxilia a depuração, **não substitui** trilha de auditoria
persistente e imutável exigida em ambientes regulados.

## Guia para contribuir

Veja o [roteiro de testes e manutenção](docs/GUIA_DE_VALIDACAO.md) para validar mudanças com comandos e cenários específicos deste projeto.

## Código e roteiro de estudo

Como garantir que o mesmo identificador receba uma decisão consistente após novas consultas? O [guia de engenharia reversa](docs/ENGENHARIA_REVERSA.md) reúne o mapa dos módulos e uma pergunta técnica baseada no projeto.
