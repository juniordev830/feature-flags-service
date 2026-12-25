# Complementos de avisos de execução

Textos originais verificados nos commits upstream:

- JSpecify 1.0.1, Apache-2.0: [LICENSE](https://github.com/jspecify/jspecify/blob/ce9bec0b8895f424d999d31e3a1bd33694ee4c0c/LICENSE), blob `d645695673349e3947e8e5ae42332d0ac3164cd7`. O código upstream atribui copyright aos JSpecify Authors; o arquivo de licença não contém o texto de atribuição de cada arquivo.
- Logback 1.5.38: [LICENSE.txt](https://github.com/qos-ch/logback/blob/d04984a41fce42977466f45a2f076f0ee5cc4207/LICENSE.txt), blob `55db596024ff8936b274fd0e12197dd116af0472`; os avisos dos módulos [core](https://github.com/qos-ch/logback/blob/d04984a41fce42977466f45a2f076f0ee5cc4207/logback-core/LICENSE.txt) e [classic](https://github.com/qos-ch/logback/blob/d04984a41fce42977466f45a2f076f0ee5cc4207/logback-classic/LICENSE.txt) são byte a byte idênticos. O [POM](https://github.com/qos-ch/logback/blob/d04984a41fce42977466f45a2f076f0ee5cc4207/pom.xml) declara EPL-2.0 ou LGPL-2.1-only. São declarações, não o texto integral de uma das duas licenças.

## Verificação de identidade e fonte correspondente

O lock [runtime-lock.json](runtime-lock.json) contém os SHA-256 dos 34 JARs
extraídos do JAR executável no [CI do commit de referência](https://github.com/juniordev830/feature-flags-service/actions/runs/51626404172).
A opção `--check-runtime-lock` rejeita adições, remoções ou hashes alterados.
Não é um certificado de direitos: qualquer atualização requer nova auditoria.
Complementos são aplicados somente quando nome **e hash** correspondem.

Para preparar a via EPL-2.0 de Logback, preservamos a declaração original,
o [texto integral EPL-2.0](epl-2.0.txt) do [SPDX v3.26.0](https://github.com/spdx/license-list-data/blob/v3.26.0/text/EPL-2.0.txt)
(blob 78756b5e9abc8f5109aeba5e8cd84b44ebcb7ada; compare com a
[licença oficial Eclipse](https://www.eclipse.org/legal/epl-2.0/)), e a árvore
fonte completa da tag oficial `v_1.5.38` (commit d04984a41fce42977466f45a2f076f0ee5cc4207),
com os módulos core/classic, arquivos de build e avisos. Os JARs correspondentes
são `ch.qos.logback:logback-core:1.5.38` e
`ch.qos.logback:logback-classic:1.5.38`, com os hashes fixados no lock.
Obtenha a árvore pública sem executar seu código:

```bash
git clone --branch v_1.5.38 --depth 1 https://github.com/qos-ch/logback logback-upstream
test "$(git -C logback-upstream rev-parse HEAD)" = d04984a41fce42977466f45a2f076f0ee5cc4207
git -C logback-upstream archive --format=tar --prefix=logback-1.5.38/ -o "$(pwd)/logback-source.tar" HEAD
sha256sum logback-source.tar
python3 scripts/inventory-runtime.py target/feature-flags-service-0.1.0.jar runtime-notices.zip --check-security-versions --check-runtime-lock --logback-source logback-source.tar
```

SHA-256 esperado do TAR: `914e491172dc14f0ff4d164b0431f71176477ed0468548f683c7a6b132f20a59`
(6.072.320 bytes, duas construções locais idênticas). O ZIP auxiliar inclui
este TAR e seus hashes; o CI não publica a distribuição. Um distribuidor
que escolha EPL deverá acompanhar o binário com o texto de licença e a fonte
correspondente, indicando como obtê-la (incluindo destinatários que não
recebam o TAR), preservar os avisos e respeitar demais obrigações da seção 3.
A via alternativa LGPL não foi auditada. Nada altera a licença MIT do
código autoral.


## Auditoria dos artefatos exatos (25/12/2026 UTC)

Todos os 34 JARs de execução foram obtidos da distribuição primária
[Maven Central](https://repo.maven.apache.org/maven2/), sem alteração,
e confrontados byte a byte por SHA-256 com o lock da compilação CI.
Os textos de licença, atribuição e avisos embutidos foram inspecionados.
Esta auditoria define a distribuição técnica local, não parecer jurídico.

| Componentes (JARs no lock) | Licença e obrigações preservadas |
| --- | --- |
| Commons Logging 1.3.6; Log4j API/adaptador 2.25.5 | Apache-2.0; LICENSE e NOTICE originais. |
| Jackson Annotations 2.21, Core/Databind 3.1.8 | Apache-2.0; LICENSE e NOTICE, e no Core os três avisos adicionais FastDoubleParser-LICENSE (MIT), FastDoubleParser-ThirdParty-LICENSE (Boost-1.0, MIT, BSD-2-Clause) e Schubfach-LICENSE (MIT), todos conservados integralmente. |
| Micrometer Commons/Observation 1.16.9 | Apache-2.0, avisos originais de Netty, Commons Lang, Moshi e Spring. |
| SLF4J API e JUL adapter 2.0.20 | Licença MIT com copyright e texto originais. |
| Spring Framework 7.0.11 (7 módulos) | Apache-2.0; LICENSE/NOTICE incluem termos de ASM (BSD-3-Clause), CGLIB, JavaPoet e Objenesis (Apache-2.0). |
| Spring Boot 4.0.10 (9 módulos) e loader externo | Apache-2.0; LICENSE/NOTICE originais, identificação do loader explicada abaixo. |
| Tomcat 11.0.30 (core, el, websocket) | Apache-2.0; LICENSE/NOTICE do core incluem termos de schemas Java EE (CDDL-1.0) e Jakarta EE (EPL-2.0). Os 57 schemas/DTDs no JAR core são arquivos-fonte XML editáveis: 21 CDDL, 20 EPL, 16 Apache. Incluímos suas cópias exatas, mantemos cabeçalhos e caminhos, sem alterar as licenças. |
| JSpecify 1.0.1; SnakeYAML 2.7 | Apache-2.0, textos complementares e atribuições de fontes específicas abaixo. |
| Logback Core/Classic 1.5.38 | Via EPL-2.0, declarações, licença completa e árvore correspondente acima. |
| Jakarta Annotation 3.0.0 | Via EPL-2.0, licença/NOTICE incluídos no binário e árvore correspondente abaixo. |

A contagem inclui os 34 JARs aninhados; loader externo não é o 35º JAR.
Licenças permissivas não eliminam obrigações de atribuição, preservação
de avisos, condições de redistribuição e não endosso. Não se deve
reaplicar MIT ao código/licenças de terceiros.

### JSpecify e SnakeYAML

Os seguintes artefatos fonte publicados e POMs confirmam a versão e licença
(links apontam para distribuições primárias, não para reempacotamentos):

- [JSpecify 1.0.1 sources](https://repo.maven.apache.org/maven2/org/jspecify/jspecify/1.0.1/jspecify-1.0.1-sources.jar):
  SHA-256 `230c491aac6d2a2b7e66b68d4331b1d2626f1bf3a372c33bbe2b077297e46c45`.
  [POM](https://repo.maven.apache.org/maven2/org/jspecify/jspecify/1.0.1/jspecify-1.0.1.pom).
  O JAR binário bate com o lock; suas cinco fontes Java contêm as
  atribuições de 2018-2020 e 2022, preservadas em
  [ATTRIBUTION](jspecify-1.0.1-ATTRIBUTION.txt).
- [SnakeYAML 2.7 sources](https://repo.maven.apache.org/maven2/org/yaml/snakeyaml/2.7/snakeyaml-2.7-sources.jar):
  SHA-256 `f7b972dfc3d51ad08af2f6a6e828b4ed449c718ab6b57673238e6d0460a1a626`.
  [POM](https://repo.maven.apache.org/maven2/org/yaml/snakeyaml/2.7/snakeyaml-2.7.pom).
  O binário bate com o lock; POM declara Apache-2.0, 120 fontes Java têm
  os cabeçalhos Apache-2.0, 117 atribuições a SnakeYAML e três a Google Inc.
  Preservamos o [texto integral](snakeyaml-2.7-LICENSE.txt) Apache-2.0
  (idêntico ao texto integral publicado por JSpecify) e
  [atribuições](snakeyaml-2.7-ATTRIBUTION.txt). Nenhum dos dois JARs
  publicados (binário/fonte) contém NOTICE separado. A tag
  `snakeyaml-2.7` é indicada no POM oficial em Codeberg;
  acesso Git ao Codeberg retornou HTTP 429, portanto a auditoria baseia-se
  nos artefatos publicados e suas fontes, sem afirmar conferência da árvore Git
  ou de avisos que não acompanham esses artefatos.

### Jakarta Annotation 3.0.0 (via EPL-2.0)

O [POM oficial](https://repo.maven.apache.org/maven2/jakarta/annotation/jakarta.annotation-api/3.0.0/jakarta.annotation-api-3.0.0.pom)
declara EPL-2.0 / GPL-2.0 com Classpath-exception. Utiliza-se a via
EPL-2.0; a via secundária GPL não recebeu auditoria. O
[artefato fonte 3.0.0](https://repo.maven.apache.org/maven2/jakarta/annotation/jakarta.annotation-api/3.0.0/jakarta.annotation-api-3.0.0-sources.jar)
SHA-256 `142dfd2343429df2aac3e1cfacfacc21c8393112c0e0280d3628648d9b612470`
contém LICENSE.md e NOTICE.md idênticos aos do JAR binário (SHA-256 do
binário no lock) e da árvore oficial da tag
[3.0.0](https://github.com/jakartaee/common-annotations-api/tree/d456606ef104b5602700d7a2414f812e48a8a694).
A árvore contém código, arquivos de build e avisos. Para fornecer fonte
correspondente, archive a revisão exata, sem executar código:

```bash
git clone --branch 3.0.0 --depth 1 https://github.com/jakartaee/common-annotations-api jakarta-upstream
test "$(git -C jakarta-upstream rev-parse HEAD)" = d456606ef104b5602700d7a2414f812e48a8a694
git -C jakarta-upstream archive --format=tar --prefix=jakarta.annotation-api-3.0.0/ -o "$(pwd)/jakarta-source.tar" HEAD
sha256sum jakarta-source.tar
```

SHA-256 esperado: `009587ef1a9db6c071014e3ac27e28dc415b1d19a3bb025f97d8b84cec0beea4`
(266.240 bytes, dois arquivos TAR locais idênticos).
Acompanhe o binário com esses fontes e os avisos; informe destinatários
como acessar source code, mantenha EPL-2.0 e cumpra a seção 3 também
para Jakarta Annotation. Nenhuma alteração dessas bibliotecas é introduzida.

### Spring Boot 4.0.10 loader (fora de BOOT-INF/lib)

O [loader oficial](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-loader/4.0.10/spring-boot-loader-4.0.10.jar),
SHA-256 `808e75e834a6dcefb91e23118361ee980c36f521be35422eecdee98b86afae67`,
e o loader incorporado pelo
[loader-tools](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-loader-tools/4.0.10/spring-boot-loader-tools-4.0.10.jar)
(SHA-256 `ea25c17a1f966b33a7520fef771f23168ea89f43a7245b45fcdce24dd9dbfd68`,
entrada `META-INF/loader/spring-boot-loader.jar`, SHA-256
`fc5816210e54510ebe066cc04d7dfeb7044fbfb0908b78264823149423d2f657`)
diferem como ZIPs, porém os 99 arquivos CLASS e o provider de filesystem
em META-INF/services têm nomes e bytes idênticos. O
[artefato fonte](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-loader/4.0.10/spring-boot-loader-4.0.10-sources.jar)
tem SHA-256 `b9658bcad7de106d3e58b0bb83ffe6f56b3a69d3425c1ac6fbd754b6306f796a`
e os avisos [LICENSE](spring-boot-loader-4.0.10-LICENSE.txt) /
[NOTICE](spring-boot-loader-4.0.10-NOTICE.txt) Apache-2.0 são idênticos
às duas distribuições do loader.
O hash do manifesto ordenado de SHA-256 + dois espaços + caminho +
LF de cada membro é
`82a4c80d4e3d52f31dd01a8c9c53aa73f0aa9d45c82f021efb3e8db9faddd7ff`.
`--check-loader` compara esse manifesto com todos os arquivos CLASS
externos de fato no JAR executável e o provider, rejeita diferença
inclusive adições, e extrai os avisos originais do JAR externo e os
complementos Apache-2.0 do loader.

### Montar inventário para distribuição local

Depois de obter os dois TARs correspondentes exatos:

```bash
python3 scripts/inventory-runtime.py target/feature-flags-service-0.1.0.jar runtime-notices.zip \
  --check-security-versions --check-runtime-lock --check-loader \
  --logback-source logback-source.tar --jakarta-source jakarta-source.tar
python3 -m zipfile -t runtime-notices.zip
```

Distribua apenas com o JAR original, sua licença MIT e o ZIP auxiliar,
sem remover os avisos internos dos JARs. As bibliotecas EPL e os schemas
CDDL/EPL permanecem sob suas próprias licenças; a fonte correspondente
está no ZIP, inclusive fonte XML extraída do JAR Tomcat core. Os destinatários
devem ser informados de que têm acesso a essa fonte com as licenças
aplicáveis. A auditoria usa os artefatos exatos; não concede novos direitos,
não autoriza publicação externa, não faz afirmação de conformidade de
outras versões/marcas/patentes e não altera a licença MIT do projeto.
