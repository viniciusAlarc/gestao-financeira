"""Modelo de dado da v1.

Quatro peças, fechadas na fase 0 em 2026-11-01: Conta, Categoria, Movimento e Previsto.
Em 2026-11-26 entraram `Destinacao` e `PlanoDestinacao`: o planejado mensal de uma
categoria, separado do compromisso com vencimento.

Regras de dinheiro que valem aqui dentro:
- `Decimal` com 2 casas, nunca `float`.
- Valor sempre positivo, e o sinal vem do `tipo` (receita soma, despesa subtrai).
- Saldo é **calculado** a cada leitura, nunca guardado em campo: campo de saldo à mão mente.
- Nada de exclusão física de movimento; o histórico é o produto. O desfazer é lógico
  (`cancelado` + quem/quando) e o registro sai de todos os totais, mas continua no banco.
"""

from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q, Sum

VALOR_MINIMO = Decimal("0.01")


class TipoValor(models.TextChoices):
    """Vocabulário único de sinal, compartilhado por Categoria, Movimento e Previsto."""

    RECEITA = "receita", "Receita"
    DESPESA = "despesa", "Despesa"


class NaturezaGasto(models.TextChoices):
    """Distingue gasto fixo (check direto) de variável (pede o valor ao dar check)."""

    FIXO = "fixo", "Fixo"
    VARIAVEL = "variavel", "Variável"


class Conta(models.Model):
    """Onde o dinheiro está: carteira, conta corrente. O saldo sai da soma dos movimentos."""

    class Tipo(models.TextChoices):
        CARTEIRA = "carteira", "Carteira"
        CORRENTE = "corrente", "Conta corrente"

    nome = models.CharField("nome", max_length=60, unique=True)
    tipo = models.CharField(
        "tipo", max_length=10, choices=Tipo.choices, default=Tipo.CORRENTE
    )
    saldo_inicial = models.DecimalField(
        "saldo inicial", max_digits=15, decimal_places=2, default=Decimal("0.00")
    )
    ativa = models.BooleanField("ativa", default=True)
    padrao = models.BooleanField(
        "padrão",
        default=False,
        help_text="Conta usada pelo lançamento rápido. Só uma pode ser padrão.",
    )

    class Meta:
        ordering = ["nome"]
        verbose_name = "conta"
        verbose_name_plural = "contas"
        constraints = [
            models.UniqueConstraint(
                fields=["padrao"],
                condition=Q(padrao=True),
                name="conta_padrao_unica",
            )
        ]

    def __str__(self) -> str:
        return self.nome

    def save(self, *args, **kwargs):
        """Marcar uma conta como padrão desmarca as outras (só uma é padrão)."""
        if self.padrao:
            outras = Conta.objects.filter(padrao=True)
            if self.pk:
                outras = outras.exclude(pk=self.pk)
            outras.update(padrao=False)
        super().save(*args, **kwargs)

    @property
    def saldo(self) -> Decimal:
        """Saldo inicial, mais receitas, menos despesas. Calculado, nunca guardado.

        Movimento desfeito não conta: o cancelamento é lógico, mas o efeito no saldo não.
        Quando a listagem já pré-calcula em lote (`_saldo_calculado`), evita N+1.
        """
        if hasattr(self, "_saldo_calculado"):
            return self._saldo_calculado
        totais = self.movimentos.filter(cancelado=False).aggregate(
            receitas=Sum("valor", filter=Q(tipo=TipoValor.RECEITA)),
            despesas=Sum("valor", filter=Q(tipo=TipoValor.DESPESA)),
        )
        return (
            self.saldo_inicial
            + (totais["receitas"] or Decimal("0.00"))
            - (totais["despesas"] or Decimal("0.00"))
        )


class Categoria(models.Model):
    """Para onde o dinheiro foi. Lista manual e curta (D3), sem regra automática."""

    nome = models.CharField("nome", max_length=60)
    tipo = models.CharField("tipo", max_length=10, choices=TipoValor.choices)
    ativa = models.BooleanField("ativa", default=True)
    entra_no_gasto = models.BooleanField(
        "entra no gasto",
        default=True,
        help_text=(
            "Desligado, a categoria continua no saldo, mas fica fora do "
            "\"gasto do mês\" e do relatório (ex.: Investimento)."
        ),
    )

    class Meta:
        ordering = ["tipo", "nome"]
        verbose_name = "categoria"
        verbose_name_plural = "categorias"
        constraints = [
            models.UniqueConstraint(
                fields=["nome", "tipo"], name="categoria_nome_e_tipo_unicos"
            )
        ]

    def __str__(self) -> str:
        return f"{self.nome} ({self.get_tipo_display().lower()})"


class Movimento(models.Model):
    """Uma receita ou despesa que já aconteceu. É a base do "gasto atual"."""

    class Origem(models.TextChoices):
        MANUAL = "manual", "Manual"
        PLUGGY = "pluggy", "Pluggy"
        # Mantido porque movimentos já importados na fase 7 podem ter este valor.
        INTER = "inter", "Inter"
        # Importado da API Pix do Efí (integração de 2026-11-28).
        EFI = "efi", "Efí"

    data = models.DateField("data")
    valor = models.DecimalField(
        "valor",
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(VALOR_MINIMO)],
    )
    tipo = models.CharField("tipo", max_length=10, choices=TipoValor.choices)
    conta = models.ForeignKey(
        Conta, on_delete=models.PROTECT, related_name="movimentos", verbose_name="conta"
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="movimentos",
        verbose_name="categoria",
    )
    descricao = models.CharField("descrição", max_length=120, blank=True)
    origem = models.CharField(
        "origem", max_length=10, choices=Origem.choices, default=Origem.MANUAL
    )
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="movimentos",
        verbose_name="criado por",
    )
    id_externo = models.CharField(
        "id externo",
        max_length=100,
        null=True,
        blank=True,
        help_text=(
            "Id da transação na origem (ex.: idTransacao do Inter). "
            "Vazio em lançamento manual."
        ),
    )
    cancelado = models.BooleanField("cancelado", default=False)
    cancelado_em = models.DateTimeField("cancelado em", null=True, blank=True)
    cancelado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="movimentos_cancelados",
        verbose_name="cancelado por",
        null=True,
        blank=True,
    )
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        ordering = ["-data", "-id"]
        verbose_name = "movimento"
        verbose_name_plural = "movimentos"
        indexes = [
            models.Index(fields=["data"], name="movimento_data_idx"),
            models.Index(fields=["tipo", "data"], name="movimento_tipo_data_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["conta", "id_externo"],
                condition=Q(id_externo__isnull=False),
                name="movimento_id_externo_unico_por_conta",
            ),
            models.CheckConstraint(
                condition=Q(cancelado=False)
                | Q(cancelado_em__isnull=False, cancelado_por__isnull=False),
                name="movimento_cancelado_tem_quem_e_quando",
            ),
        ]

    def __str__(self) -> str:
        rotulo = self.descricao or self.categoria.nome
        return f"{self.data:%d/%m/%Y} · {rotulo} · {self.valor}"

    @property
    def pode_ser_editado(self) -> bool:
        """Editar só lançamento manual e ativo, e nunca o que veio de um previsto pago.

        Editar um pagamento desalinharia `Previsto.valor` do `Movimento.valor`; para
        corrigir esse caso, o caminho é desfazer o pagamento e lançar de novo.
        """
        return (
            self.origem == self.Origem.MANUAL
            and not self.cancelado
            and getattr(self, "previsto", None) is None
        )

    @property
    def pode_ser_desfeito(self) -> bool:
        """Só lançamento manual ativo. Importado do banco não: o banco é a fonte."""
        return self.origem == self.Origem.MANUAL and not self.cancelado


class GastoFixo(models.Model):
    """Gasto mensal fixo cadastrado uma vez (decisão de 2026-11-08).

    Cada mês gera um `Previsto` a partir deste cadastro. Editar atualiza o mês
    corrente se ele ainda estiver aberto; desativar para de gerar os seguintes.
    O cadastro não é apagado: o histórico dos meses já gerados fica.
    """

    descricao = models.CharField("descrição", max_length=120)
    natureza = models.CharField(
        "natureza",
        max_length=10,
        choices=NaturezaGasto.choices,
        default=NaturezaGasto.FIXO,
    )
    valor = models.DecimalField(
        "valor",
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(VALOR_MINIMO)],
    )
    dia_vencimento = models.PositiveSmallIntegerField(
        "dia do vencimento",
        validators=[MinValueValidator(1), MaxValueValidator(31)],
        null=True,
        blank=True,
        help_text="Dia do mês (1 a 31); em mês mais curto, cai no último dia. Opcional em gasto variável.",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="gastos_fixos",
        verbose_name="categoria",
    )
    conta = models.ForeignKey(
        Conta,
        on_delete=models.PROTECT,
        related_name="gastos_fixos",
        verbose_name="conta",
    )
    ativo = models.BooleanField("ativo", default=True)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        ordering = ["descricao"]
        verbose_name = "gasto fixo"
        verbose_name_plural = "gastos fixos"

    def __str__(self) -> str:
        dia = f"todo dia {self.dia_vencimento}" if self.dia_vencimento else "sem dia fixo"
        return f"{self.descricao} · {dia} · {self.valor}"

    def clean(self):
        super().clean()
        if self.natureza == NaturezaGasto.FIXO and self.dia_vencimento is None:
            raise ValidationError(
                {"dia_vencimento": "Informe o dia do vencimento para gasto fixo."}
            )


class EntradaFixa(models.Model):
    """Entrada mensal fixa cadastrada uma vez (decisão de 2026-11-22).

    Espelha o `GastoFixo` do lado da receita: cada mês gera um `Previsto` de
    receita a partir deste cadastro (o salário é o caso típico). Editar atualiza
    o mês corrente se ele ainda estiver aberto; desativar para de gerar os
    seguintes. O cadastro não é apagado: o histórico dos meses já gerados fica.

    Decisão futura registrada no `PENDENCIAS.md`: generalizar `GastoFixo` e
    `EntradaFixa` num só modelo. Agora não, para não mexer no gasto fixo.
    """

    descricao = models.CharField("descrição", max_length=120)
    valor = models.DecimalField(
        "valor",
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(VALOR_MINIMO)],
    )
    dia_recebimento = models.PositiveSmallIntegerField(
        "dia do recebimento",
        validators=[MinValueValidator(1), MaxValueValidator(31)],
        help_text="Dia do mês (1 a 31); em mês mais curto, cai no último dia.",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="entradas_fixas",
        verbose_name="categoria",
    )
    conta = models.ForeignKey(
        Conta,
        on_delete=models.PROTECT,
        related_name="entradas_fixas",
        verbose_name="conta",
    )
    ativo = models.BooleanField("ativo", default=True)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        ordering = ["descricao"]
        verbose_name = "entrada fixa"
        verbose_name_plural = "entradas fixas"

    def __str__(self) -> str:
        return f"{self.descricao} · todo dia {self.dia_recebimento} · {self.valor}"


class Destinacao(models.Model):
    """Planejamento mensal de uma categoria de despesa (decisão de 2026-11-26).

    Não tem vencimento, conta nem status: o gasto é a soma dos movimentos da
    categoria no mês, e o número que importa é `planejado − gasto = resta`.
    Pagar em partes é normal; não existe check "Pago".

    O cadastro é a intenção que se repete todo mês; `PlanoDestinacao` guarda a
    fotografia de cada mês para o passado não mudar quando o valor é editado.
    """

    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="destinacoes",
        verbose_name="categoria",
    )
    valor = models.DecimalField(
        "valor mensal",
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(VALOR_MINIMO)],
    )
    ativa = models.BooleanField("ativa", default=True)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        ordering = ["categoria__nome"]
        verbose_name = "destinação"
        verbose_name_plural = "destinações"
        constraints = [
            models.UniqueConstraint(
                fields=["categoria"],
                condition=Q(ativa=True),
                name="destinacao_ativa_unica_por_categoria",
            )
        ]

    def __str__(self) -> str:
        return f"{self.categoria.nome} · {self.valor}"


class PlanoDestinacao(models.Model):
    """O valor planejado de uma destinação em um mês (decisão de 2026-11-26).

    É a fotografia que congela o histórico: editar o cadastro atualiza o plano
    do mês corrente, nunca o dos meses anteriores. Não guarda gasto: ele é
    calculado a cada leitura, somando os movimentos da categoria.
    """

    destinacao = models.ForeignKey(
        Destinacao,
        on_delete=models.PROTECT,
        related_name="planos",
        verbose_name="destinação",
    )
    competencia = models.DateField(
        "competência",
        help_text="Primeiro dia do mês a que o plano pertence.",
    )
    valor = models.DecimalField(
        "valor",
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(VALOR_MINIMO)],
    )
    ativo = models.BooleanField(
        "ativo",
        default=True,
        help_text=(
            "Desligado, a destinação não vale neste mês: sai da lista e do "
            "total, mas o plano fica guardado para poder voltar."
        ),
    )
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        ordering = ["competencia", "destinacao__categoria__nome"]
        verbose_name = "plano de destinação"
        verbose_name_plural = "planos de destinação"
        indexes = [
            models.Index(fields=["competencia"], name="plano_dest_comp_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["destinacao", "competencia"],
                name="plano_destinacao_unico_por_mes",
            )
        ]

    def __str__(self) -> str:
        return (
            f"{self.destinacao.categoria.nome} · "
            f"{self.competencia:%m/%Y} · {self.valor}"
        )


class Previsto(models.Model):
    """Conta a pagar com vencimento (D2). É o "comprometido à frente".

    Máquina de estados (G10):
    - aberto → pago: cria exatamente um movimento; desfazer o movimento volta para aberto.
    - aberto → ignorado: sai da lista e do total em aberto sem criar movimento; reabrir
      volta para aberto.
    A restrição do banco garante que "pago" sem movimento não existe.
    """

    class Status(models.TextChoices):
        ABERTO = "aberto", "Aberto"
        PAGO = "pago", "Pago"
        IGNORADO = "ignorado", "Ignorado"

    descricao = models.CharField("descrição", max_length=120)
    natureza = models.CharField(
        "natureza",
        max_length=10,
        choices=NaturezaGasto.choices,
        default=NaturezaGasto.FIXO,
    )
    valor = models.DecimalField(
        "valor",
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(VALOR_MINIMO)],
    )
    valor_pago = models.DecimalField(
        "valor pago",
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(VALOR_MINIMO)],
        null=True,
        blank=True,
        help_text="Valor real informado ao dar check num gasto variável.",
    )
    vencimento = models.DateField("vencimento", null=True, blank=True)
    tipo = models.CharField(
        "tipo", max_length=10, choices=TipoValor.choices, default=TipoValor.DESPESA
    )
    fixo = models.ForeignKey(
        GastoFixo,
        on_delete=models.PROTECT,
        related_name="previstos",
        verbose_name="gasto fixo",
        null=True,
        blank=True,
        help_text="Preenchido quando o previsto foi gerado de um gasto fixo.",
    )
    entrada_fixa = models.ForeignKey(
        EntradaFixa,
        on_delete=models.PROTECT,
        related_name="previstos",
        verbose_name="entrada fixa",
        null=True,
        blank=True,
        help_text="Preenchido quando o previsto foi gerado de uma entrada fixa.",
    )
    competencia = models.DateField(
        "competência",
        null=True,
        blank=True,
        help_text="Primeiro dia do mês gerado; vazio no previsto avulso.",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="previstos",
        verbose_name="categoria",
    )
    conta = models.ForeignKey(
        Conta, on_delete=models.PROTECT, related_name="previstos", verbose_name="conta"
    )
    status = models.CharField(
        "status", max_length=10, choices=Status.choices, default=Status.ABERTO
    )
    movimento = models.OneToOneField(
        Movimento,
        on_delete=models.PROTECT,
        related_name="previsto",
        verbose_name="movimento",
        null=True,
        blank=True,
        help_text="Preenchido quando o previsto é marcado como pago.",
    )

    class Meta:
        ordering = [models.F("vencimento").asc(nulls_last=True), "id"]
        verbose_name = "previsto"
        verbose_name_plural = "previstos"
        indexes = [
            models.Index(
                fields=["status", "vencimento"], name="previsto_status_venc_idx"
            )
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(status="pago", movimento__isnull=False) | ~Q(status="pago"),
                name="previsto_pago_tem_movimento",
            ),
            models.CheckConstraint(
                condition=Q(valor_pago__isnull=True) | Q(status="ignorado"),
                name="previsto_valor_pago_so_quando_resolvido",
            ),
            models.UniqueConstraint(
                fields=["fixo", "competencia"],
                condition=Q(fixo__isnull=False),
                name="previsto_fixo_competencia_unica",
            ),
            models.UniqueConstraint(
                fields=["entrada_fixa", "competencia"],
                condition=Q(entrada_fixa__isnull=False),
                name="previsto_entrada_fixa_competencia_unica",
            ),
        ]

    def __str__(self) -> str:
        venc = f"vence {self.vencimento:%d/%m/%Y}" if self.vencimento else "sem vencimento"
        return f"{self.descricao} · {venc} · {self.valor}"

    @property
    def eh_variavel(self) -> bool:
        return self.natureza == NaturezaGasto.VARIAVEL

    @property
    def valor_efetivo(self) -> Decimal:
        """Valor real pago (quando informado em gasto variável) ou o valor previsto."""
        if self.status == self.Status.IGNORADO and self.valor_pago is not None:
            return self.valor_pago
        return self.valor


class Tarefa(models.Model):
    """Tarefa da rotina diária de uma pessoa (2026-11-22; dias em 2026-11-29; horário em 2026-12-08).

    A rotina é a mesma lista todo dia: a tarefa não é recriada e o check não mora
    nela. Quem diz "concluída hoje" é `ConclusaoTarefa`, com uma linha por dia.
    Sem linha na data de hoje, a tarefa aparece em aberto; é isso que faz o check
    reiniciar à meia-noite sem apagar o histórico dos dias anteriores.

    `dias_semana` guarda os dias ISO em que a tarefa vale (0 = segunda, 6 =
    domingo), sem separador. O padrão "0123456" mantém as tarefas antigas como
    diárias. Dia fora da tarefa não entra na lista de hoje nem na conta do
    calendário, então sábado e domingo de uma tarefa de dias úteis ficam neutros.

    `horario` é opcional: tarefas com horário aparecem primeiro em ordem
    cronológica e recebem destaque visual se ainda estiverem em aberto depois do
    horário no dia de hoje; tarefas sem horário ficam no final na ordem de criação.
    """

    DIAS_DA_SEMANA = (
        ("0", "Seg"),
        ("1", "Ter"),
        ("2", "Qua"),
        ("3", "Qui"),
        ("4", "Sex"),
        ("5", "Sáb"),
        ("6", "Dom"),
    )

    dono = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tarefas",
        verbose_name="dono",
    )
    titulo = models.CharField("título", max_length=120)
    horario = models.TimeField(
        "horário",
        null=True,
        blank=True,
        help_text="Opcional. Tarefas com horário aparecem primeiro, em ordem.",
    )
    dias_semana = models.CharField(
        "dias da semana", max_length=7, default="0123456"
    )
    criada_em = models.DateTimeField("criada em", auto_now_add=True)

    class Meta:
        ordering = [models.F("horario").asc(nulls_last=True), "id"]
        verbose_name = "tarefa"
        verbose_name_plural = "tarefas"

    def __str__(self) -> str:
        return self.titulo

    @property
    def dias(self) -> set[str]:
        """Dias ISO em que a tarefa vale, para o formulário e para a leitura."""
        return set(self.dias_semana or "")

    @property
    def dias_rotulo(self) -> str:
        """Dias em texto para a seção "Outros dias": "Ter, Qui, Sáb"."""
        if len(self.dias) == 7:
            return "Todos os dias"
        return ", ".join(
            rotulo
            for valor, rotulo in self.DIAS_DA_SEMANA
            if valor in self.dias
        )

    def acontece_em(self, dia: date) -> bool:
        """Se a tarefa vale no dia (a lista de hoje e o calendário usam isto)."""
        return str(dia.weekday()) in self.dias

    def clean(self):
        """Defesa do admin e de qualquer escrita fora do TarefaForm."""
        super().clean()
        if not self.dias or not self.dias <= set("0123456"):
            raise ValidationError(
                {"dias_semana": "Escolha pelo menos um dia da semana."}
            )


class ConclusaoTarefa(models.Model):
    """Marca que uma tarefa foi concluída em um dia (2026-11-22).

    O par (tarefa, data) é único: marcar duas vezes no mesmo dia não duplica.
    Desmarcar apaga a linha do dia; o check de ontem continua no histórico.
    """

    tarefa = models.ForeignKey(
        Tarefa,
        on_delete=models.CASCADE,
        related_name="conclusoes",
        verbose_name="tarefa",
    )
    data = models.DateField("data")
    concluida_em = models.DateTimeField("concluída em", auto_now_add=True)

    class Meta:
        ordering = ["data", "id"]
        verbose_name = "conclusão de tarefa"
        verbose_name_plural = "conclusões de tarefa"
        constraints = [
            models.UniqueConstraint(
                fields=["tarefa", "data"],
                name="conclusao_tarefa_unica_por_dia",
            )
        ]

    def __str__(self) -> str:
        return f"{self.tarefa.titulo} · {self.data:%d/%m/%Y}"


class MetaAnual(models.Model):
    """Meta anual de um perfil (2026-12-26).

    Fica no final da tela de rotina, separada por ano (ex.: 2026, 2027).
    Não expira nem zera automaticamente: ao concluir, marca `concluida=True`
    e registra `concluida_em`, podendo ser desmarcada a qualquer momento.
    """

    dono = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="metas_anuais",
        verbose_name="dono",
    )
    ano = models.PositiveSmallIntegerField(
        "ano",
        validators=[MinValueValidator(2000), MaxValueValidator(2100)],
    )
    titulo = models.CharField("título", max_length=120)
    descricao = models.TextField("descrição", blank=True)
    concluida = models.BooleanField("concluída", default=False)
    concluida_em = models.DateTimeField("concluída em", null=True, blank=True)
    criada_em = models.DateTimeField("criada em", auto_now_add=True)

    class Meta:
        ordering = ["concluida", "id"]
        verbose_name = "meta anual"
        verbose_name_plural = "metas anuais"
        indexes = [
            models.Index(
                fields=["dono", "ano"], name="meta_anual_dono_ano_idx"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.ano} · {self.titulo}"
