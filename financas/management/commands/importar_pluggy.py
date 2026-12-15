"""Importa o extrato da Pluggy (Open Finance) para os movimentos (fase 7).

Suporta dois modos:
- Uma conta por vez: `--conta "Conta corrente"` (usa `PLUGGY_CLIENT_ID`,
  `PLUGGY_CLIENT_SECRET` e `PLUGGY_ITEM_ID` do `.env`).
- Múltiplas conexões (ex.: conta sua e da esposa): defina `PLUGGY_CONEXOES`
  no `.env` e rode sem `--conta` (importa todas em sequência) ou com
  `--conexao vinicius` (importa só uma).

Com `--dry-run`, mostra o que faria sem gravar nada e sem criar categoria nem
usuário.

Uso:
    .venv/bin/python manage.py importar_pluggy --dry-run
    .venv/bin/python manage.py importar_pluggy --conexao vinicius --dry-run
    .venv/bin/python manage.py importar_pluggy --conta "Conta corrente" --dry-run

Sem `--pluggy-conta` (ou `PLUGGY_<NOME>_CONTA_ID`), o comando usa a única conta
bancária (`BANK`) do item; se houver mais de uma, lista os ids e pede a escolha.
`--desde` e `--ate` (AAAA-MM-DD) limitam o período e são inclusivos.

Sai com código 1 quando alguma transação é recusada (erro) ou alguma conexão
falha, mesmo que as demais tenham sido importadas.
"""

from datetime import date

from django.core.management.base import BaseCommand, CommandError

from financas.importacao_pluggy import importar_transacoes
from financas.models import Conta
from financas.pluggy_api import (
    ErroConfiguracaoPluggy,
    ErroPluggy,
    PluggyCliente,
    ler_conexoes_pluggy,
)


class Command(BaseCommand):
    help = "Importa o extrato da Pluggy (Open Finance) para os movimentos."

    def add_arguments(self, parser):
        parser.add_argument(
            "--conta",
            help="Nome exato da conta de destino no app (modo de conta única).",
        )
        parser.add_argument(
            "--conexao",
            help=(
                "Nome de uma conexão configurada em PLUGGY_CONEXOES "
                "(ex.: vinicius). Sem --conta nem --conexao, importa todas."
            ),
        )
        parser.add_argument(
            "--pluggy-conta",
            help=(
                "Id da conta na Pluggy. Sem ele, usa a única conta bancária (BANK) "
                "do item."
            ),
        )
        parser.add_argument(
            "--desde", help="Data inicial do período (AAAA-MM-DD), inclusiva."
        )
        parser.add_argument(
            "--ate", help="Data final do período (AAAA-MM-DD), inclusiva."
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simula a importação sem gravar nada.",
        )

    def handle(self, *args, **opcoes):
        desde = self._ler_data("--desde", opcoes["desde"])
        ate = self._ler_data("--ate", opcoes["ate"])
        if desde and ate and desde > ate:
            raise CommandError("--desde não pode ser depois de --ate.")

        nome_conta = opcoes.get("conta")
        nome_conexao = opcoes.get("conexao")
        if nome_conta and nome_conexao:
            raise CommandError("Use --conta ou --conexao, não os dois juntos.")

        if nome_conta:
            self._importar_uma(
                nome_conta=nome_conta,
                cliente=PluggyCliente(),
                item_id=None,
                pluggy_conta_id=opcoes["pluggy_conta"],
                desde=desde,
                ate=ate,
                dry_run=opcoes["dry_run"],
            )
            return

        try:
            conexoes = ler_conexoes_pluggy()
        except ErroConfiguracaoPluggy as erro:
            raise CommandError(f"Pluggy: {erro}") from erro

        if not conexoes:
            raise CommandError(
                "Nenhuma conexão Pluggy configurada. Defina PLUGGY_CONEXOES ou "
                "IMPORT_CONTA no .env, ou informe --conta."
            )

        if nome_conexao:
            alvo = next(
                (c for c in conexoes if c.nome.lower() == nome_conexao.lower()),
                None,
            )
            if alvo is None:
                disponiveis = ", ".join(c.nome for c in conexoes)
                raise CommandError(
                    f"Conexão Pluggy não encontrada: {nome_conexao!r}. "
                    f"Conexões configuradas: {disponiveis}."
                )
            self._importar_conexao(
                alvo,
                pluggy_conta_override=opcoes["pluggy_conta"],
                desde=desde,
                ate=ate,
                dry_run=opcoes["dry_run"],
            )
            return

        falhas = []
        for conexao in conexoes:
            self.stdout.write(f"--- Conexão: {conexao.nome} ---")
            try:
                self._importar_conexao(
                    conexao,
                    pluggy_conta_override=opcoes["pluggy_conta"],
                    desde=desde,
                    ate=ate,
                    dry_run=opcoes["dry_run"],
                )
            except CommandError as erro:
                falhas.append((conexao.nome, str(erro)))
                self.stderr.write(f"Erro na conexão {conexao.nome}: {erro}")

        if falhas:
            resumo = "; ".join(f"{nome}: {motivo}" for nome, motivo in falhas)
            raise CommandError(f"Falha na importação de: {resumo}")

    def _importar_conexao(
        self, conexao, pluggy_conta_override=None, desde=None, ate=None, dry_run=False
    ):
        cliente = PluggyCliente(
            client_id=conexao.client_id or None,
            client_secret=conexao.client_secret or None,
        )
        self._importar_uma(
            nome_conta=conexao.conta,
            cliente=cliente,
            item_id=conexao.item_id or None,
            pluggy_conta_id=pluggy_conta_override or conexao.pluggy_conta_id or None,
            desde=desde,
            ate=ate,
            dry_run=dry_run,
        )

    def _importar_uma(
        self,
        nome_conta,
        cliente,
        item_id,
        pluggy_conta_id,
        desde,
        ate,
        dry_run,
    ):
        conta = self._achar_conta(nome_conta)
        try:
            conta_pluggy = self._escolher_conta_pluggy(
                cliente, pluggy_conta_id, item_id=item_id
            )
            transacoes = cliente.transacoes(
                conta_pluggy["id"], desde=desde, ate=ate
            )
        except ErroPluggy as erro:
            raise CommandError(f"Pluggy: {erro}") from erro

        relatorio = importar_transacoes(transacoes, conta, dry_run=dry_run)
        self._imprimir_resumo(relatorio, conta, conta_pluggy)

        if relatorio.erros:
            raise CommandError(
                f"{len(relatorio.erros)} transação(ões) recusada(s); "
                "a importação terminou com erro."
            )

    def _achar_conta(self, nome):
        conta = Conta.objects.filter(nome=nome).first()
        if conta is None:
            disponiveis = (
                ", ".join(Conta.objects.values_list("nome", flat=True)) or "nenhuma"
            )
            raise CommandError(
                f"Conta não encontrada: {nome!r}. Contas existentes: {disponiveis}."
            )
        return conta

    def _ler_data(self, rotulo, texto):
        if not texto:
            return None
        try:
            return date.fromisoformat(texto)
        except ValueError as erro:
            raise CommandError(
                f"{rotulo} inválida: {texto!r} (use o formato AAAA-MM-DD)"
            ) from erro

    def _escolher_conta_pluggy(self, cliente, id_pedido, item_id=None):
        """Devolve a conta da Pluggy a ler, exigindo escolha quando há ambiguidade."""
        contas = cliente.contas(item_id=item_id) if item_id else cliente.contas()
        if id_pedido:
            for conta in contas:
                if conta.get("id") == id_pedido:
                    return conta
            raise CommandError(
                f"Conta da Pluggy não encontrada: {id_pedido!r}. "
                f"Contas do item: {self._listar_contas(contas)}."
            )

        bancarias = [conta for conta in contas if conta.get("type") == "BANK"]
        if len(bancarias) == 1:
            return bancarias[0]
        if not bancarias:
            raise CommandError(
                "Nenhuma conta bancária (BANK) no item da Pluggy. "
                f"Contas existentes: {self._listar_contas(contas)}."
            )
        raise CommandError(
            "Mais de uma conta bancária no item; escolha com --pluggy-conta: "
            f"{self._listar_contas(bancarias)}."
        )

    def _listar_contas(self, contas):
        partes = []
        for conta in contas:
            rotulo = " ".join(
                parte
                for parte in (_texto(conta.get("name")), _texto(conta.get("number")))
                if parte
            )
            partes.append(f"{conta.get('id')} ({conta.get('type')}: {rotulo or 'sem nome'})")
        return "; ".join(partes) or "nenhuma"

    def _imprimir_resumo(self, relatorio, conta, conta_pluggy):
        if relatorio.dry_run:
            self.stdout.write("Simulação (--dry-run): nada foi gravado.")
        self.stdout.write(f"Conta: {conta.nome}")
        nome_pluggy = " ".join(
            parte
            for parte in (
                _texto(conta_pluggy.get("name")),
                _texto(conta_pluggy.get("number")),
            )
            if parte
        )
        self.stdout.write(
            f"Conta na Pluggy: {nome_pluggy or 'sem nome'} ({conta_pluggy.get('id')})"
        )
        self.stdout.write(f"Transações lidas: {relatorio.total}")
        rotulo_criados = "Seriam criados" if relatorio.dry_run else "Criados"
        self.stdout.write(f"{rotulo_criados}: {len(relatorio.criados)}")
        rotulo_atualizados = (
            "Seriam atualizados" if relatorio.dry_run else "Atualizados"
        )
        self.stdout.write(f"{rotulo_atualizados}: {len(relatorio.atualizados)}")
        self.stdout.write(f"Pulados: {len(relatorio.pulados)}")
        self.stdout.write(f"Erros: {len(relatorio.erros)}")
        for pulo in relatorio.pulados:
            self.stdout.write(f"  pulado {pulo.id_transacao}: {pulo.motivo}")
        for erro in relatorio.erros:
            self.stderr.write(
                f"  erro {erro.id_transacao or '(sem id)'}: {erro.motivo}"
            )
        if relatorio.categorias_vistas:
            self.stdout.write("Categorias na Pluggy (para o mapeamento do P2-15):")
            for nome, quantidade in sorted(
                relatorio.categorias_vistas.items(), key=lambda item: (-item[1], item[0])
            ):
                self.stdout.write(f"  {nome}: {quantidade}")


def _texto(valor) -> str:
    if valor is None:
        return ""
    return str(valor).strip()
