"""Importa os Pix do Efí para os movimentos (integração Efí, Fase 1).

Lê os Pix recebidos (`GET /v2/pix`) e enviados (`GET /v2/gn/pix/enviados`) do
período e grava `Movimento` com `origem = efi`. Com `--dry-run`, mostra o que
faria sem gravar nada e sem criar categoria nem usuário.

Uso:
    .venv/bin/python manage.py importar_efi --conta "Efí" --dry-run

A consulta é feita **dia a dia** de propósito: a documentação do Efí não informa
o parâmetro de página na requisição (conferida em 2026-11-28), então uma janela
longa poderia devolver mais de uma página e a importação perderia lançamento. Um
dia de conta pessoal cabe em uma página.

Sem `--desde` e `--ate`, o período é os últimos 7 dias (hoje incluído), como na
rotina da Pluggy. `--conferir-saldo` compara o saldo do Efí com o saldo calculado
pelo app, sem gravar nada.

Sai com código 1 quando algum Pix é recusado (erro), mesmo que os demais tenham
sido importados.
"""

from datetime import date, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from financas.efi_api import EfiCliente, ErroEfi
from financas.importacao_efi import data_de_corte, importar_pix
from financas.models import Conta

JANELA_PADRAO_DIAS = 7


class Command(BaseCommand):
    help = "Importa os Pix do Efí (recebidos e enviados) para os movimentos."

    def add_arguments(self, parser):
        parser.add_argument(
            "--conta", required=True, help="Nome exato da conta de destino no app."
        )
        parser.add_argument(
            "--desde",
            help=(
                "Data inicial do período (AAAA-MM-DD), inclusiva. "
                f"Padrão: {JANELA_PADRAO_DIAS} dias atrás."
            ),
        )
        parser.add_argument(
            "--ate",
            help="Data final do período (AAAA-MM-DD), inclusiva. Padrão: hoje.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simula a importação sem gravar nada.",
        )
        parser.add_argument(
            "--conferir-saldo",
            action="store_true",
            help="Compara o saldo do Efí com o saldo calculado pelo app.",
        )

    def handle(self, *args, **opcoes):
        conta = self._achar_conta(opcoes["conta"])
        ate = self._ler_data("--ate", opcoes["ate"]) or timezone.localdate()
        desde = self._ler_data("--desde", opcoes["desde"]) or (
            ate - timedelta(days=JANELA_PADRAO_DIAS - 1)
        )
        if desde > ate:
            raise CommandError("--desde não pode ser depois de --ate.")
        try:
            corte = data_de_corte()
        except ValueError as erro:
            raise CommandError(str(erro)) from erro

        cliente = EfiCliente()
        recebidos = []
        enviados = []
        saldo_efi = None
        try:
            for dia in _dias(desde, ate):
                recebidos.extend(cliente.pix_recebidos(dia, dia))
                enviados.extend(cliente.pix_enviados(dia, dia))
            if opcoes["conferir_saldo"]:
                saldo_efi = cliente.saldo()
        except ErroEfi as erro:
            raise CommandError(f"Efí: {erro}") from erro

        relatorio = importar_pix(
            recebidos,
            enviados,
            conta,
            dry_run=opcoes["dry_run"],
            data_corte=corte,
        )
        self._imprimir_resumo(
            relatorio,
            conta,
            desde=desde,
            ate=ate,
            recebidos=len(recebidos),
            enviados=len(enviados),
            saldo_efi=saldo_efi,
            corte=corte,
        )

        if relatorio.erros:
            raise CommandError(
                f"{len(relatorio.erros)} Pix recusado(s); "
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

    def _imprimir_resumo(
        self, relatorio, conta, *, desde, ate, recebidos, enviados, saldo_efi, corte
    ):
        if relatorio.dry_run:
            self.stdout.write("Simulação (--dry-run): nada foi gravado.")
        self.stdout.write(f"Conta: {conta.nome}")
        self.stdout.write(f"Período: {desde:%d/%m/%Y} a {ate:%d/%m/%Y} (dia a dia)")
        if corte is not None:
            self.stdout.write(f"Corte: {corte:%d/%m/%Y} (antes dele é pulado)")
        self.stdout.write(f"Pix recebidos lidos: {recebidos}")
        self.stdout.write(f"Pix enviados lidos: {enviados}")
        rotulo_criados = "Seriam criados" if relatorio.dry_run else "Criados"
        self.stdout.write(f"{rotulo_criados}: {len(relatorio.criados)}")
        self.stdout.write(f"Pulados: {len(relatorio.pulados)}")
        self.stdout.write(f"Erros: {len(relatorio.erros)}")
        for pulo in relatorio.pulados:
            self.stdout.write(f"  pulado {pulo.id_pix}: {pulo.motivo}")
        for erro in relatorio.erros:
            self.stderr.write(
                f"  erro {erro.id_pix or '(sem id)'}: {erro.motivo}"
            )

        if saldo_efi is not None:
            saldo_app = conta.saldo
            self.stdout.write(f"Saldo no Efí: {saldo_efi:.2f}")
            self.stdout.write(f"Saldo no app: {saldo_app:.2f}")
            self.stdout.write(f"Diferença: {saldo_efi - saldo_app:.2f}")


def _dias(desde, ate):
    """Todos os dias de `desde` até `ate`, inclusive (a consulta é dia a dia)."""
    dia = desde
    while dia <= ate:
        yield dia
        dia += timedelta(days=1)
