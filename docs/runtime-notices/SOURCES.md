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

## Pendências da redistribuição comercial

O status de texto embutido não é autorização. Ainda falta conferir o
artefato de fonte/licença específico de SnakeYAML 2.7 (o histórico do
projeto declara Apache-2.0, mas não se substitui a comprovação da versão);
atribuições completas JSpecify; o texto e a opção de licença aplicável de
Jakarta Annotation 3.0.0; e os demais avisos, incluindo classes do loader
Spring Boot fora dos JARs aninhados. O lock não resolve essas obrigações.
Não redistribua o pacote comercial até concluir a revisão. Nenhuma
publicação ou alteração do modelo de licença está autorizada por este documento.
