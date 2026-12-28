# Identidade do aplicativo Android

Use Python 3.11 ou superior para ler TOML. Na pasta do aplicativo, ao lado
de `app.py`, crie um `pyproject.toml` ou complete o existente.

```toml
[project]
name = "minha-loja"
version = "2.1.0"
authors = [{name = "Equipe da Loja"}]

[tool.pymtiger.android]
app = "app"
name = "Minha Loja"
application_id = "br.com.exemplo.loja"
owner = "Minha Empresa Ltda."
version_code = 42
min_sdk = 24
compile_sdk = 35
target_sdk = 35
background = "#10192D"
# icon = "icone.png"
```

Execute na raiz dos fontes com o host Android atualizado do PyMTiger.
Para projetos externos, defina `PYMTIGER_ANDROID_HOST` apontando para
`exemplos/mobile/android` do repositório.

```sh
python -m pymtiger doctor android
python -m pymtiger build apk
python -m pymtiger build aab
```

- `app` indica o módulo Python sem a extensão. Mantenha o mesmo
  `application_id` ao atualizar o aplicativo.
- O nome exibido, a versão e o proprietário usam `project.name`,
  `project.version` e o nome do primeiro autor como padrão. Use `name`,
  `version_name` e `owner` na seção Android para personalizá-los.
- Informe `version_code` como inteiro de 1 a 2100000000 e aumente-o a cada
  publicação. O valor é independente da versão exibida.
- O pacote contém `assets/pymtiger-app.json` com nome, identificador,
  proprietário, versão e número da compilação. O proprietário é uma declaração
  pública. A assinatura continua separada. Não grave credenciais no perfil.
- Os SDKs seguem a ordem `24 <= min_sdk <= target_sdk <= compile_sdk`.
  Para Android 17, defina `compile_sdk = 37` e `target_sdk = 37`.
  Instale a plataforma Android 37 e o Build Tools 37.0.0 no SDK Manager.
  Mantenha também o Build Tools 34.0.0 usado pelo plugin Android 8.5.2.
  O comando de build seleciona o AAPT2 37 inclusive com `--offline`.
  Quando a plataforma se chama `android-37.0`, o PyMTiger prepara uma
  cópia temporária compatível com o plugin e preserva o SDK instalado.
  Projetos que omitem os dois campos usam a API 35, com Android 7 (API 24) como mínimo. O APK inclui arm64-v8a e x86_64 por padrão. Use `--abi` para selecionar apenas uma arquitetura.
- O ícone opcional deve ser um PNG quadrado do projeto. Seu caminho é relativo ao TOML.

Sem a seção Android, o build mantém o comportamento anterior. As opções
`--app`, `--campo` e `--config` têm prioridade sobre a descoberta automática.
Perfis JSON continuam disponíveis com `--config`, inclusive no Python 3.10.

Para compilar o [exemplo da Galeria](../exemplos/mobile/pyproject.toml)
a partir da raiz do repositório, execute
`python -m pymtiger build apk --config exemplos/mobile/pyproject.toml`.
