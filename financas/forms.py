"""Formulários do app.

O formulário rápido da fase 3 lança com **valor e categoria**; a descrição é
opcional e serve para diferenciar lançamentos da mesma categoria (2026-11-08).
O formulário da fase 4 cria gastos previstos com descrição, vencimento, valor e
categoria.
"""

import unicodedata
from decimal import Decimal

from django import forms
from django.db.models import Q
from django.utils import timezone

from .models import (
    Categoria,
    Conta,
    Destinacao,
    EntradaFixa,
    GastoFixo,
    MetaAnual,
    Movimento,
    NaturezaGasto,
    Previsto,
    Tarefa,
    TipoValor,
)


def _chave_alfabetica(categoria):
    """Chave que ignora acento e caixa: "Água" é ordenada como "agua"."""
    sem_acento = unicodedata.normalize("NFKD", categoria.nome)
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return (sem_acento.casefold(), categoria.tipo, categoria.pk)


def _opcoes_de_categoria(campo, categorias, lista_pronta=None):
    """Deixa as opções do campo Categoria em ordem alfabética de verdade (2026-11-08).

    A ordenação do banco (`tipo`, `nome`) não serve para achar categoria: compara
    byte a byte, então "Água" e "Ótica" caem depois de "Z", e a lista do formulário
    fica na ordem em que o banco devolveu, misturando despesa e receita por bloco.
    A lista é curta, então ordenar aqui em Python custa nada.

    Quando a view já carregou as categorias ativas em memória (`lista_pronta`),
    evita repetir a consulta SQL no `__init__` de cada formulário.
    """
    campo.queryset = categorias
    campo.empty_label = "Escolha a categoria"
    itens = lista_pronta if lista_pronta is not None else categorias
    ordenadas = sorted(itens, key=_chave_alfabetica)
    campo.choices = [("", campo.empty_label)] + [(c.pk, str(c)) for c in ordenadas]


class ValorBrasileiroField(forms.DecimalField):
    """Aceita "30,50" e "30.50".

    O locale pt_BR não está instalado no WSL, então a conversão é feita aqui:
    com vírgula, o ponto de milhar some e a vírgula vira ponto decimal.
    """

    def to_python(self, value):
        if isinstance(value, str):
            texto = value.strip()
            if "," in texto:
                texto = texto.replace(".", "").replace(",", ".")
            value = texto
        return super().to_python(value)

    def prepare_value(self, value):
        """Mostra Decimal com vírgula (ex.: edição de lançamento); entrada aceita os dois."""
        if isinstance(value, Decimal):
            return f"{value:.2f}".replace(".", ",")
        return super().prepare_value(value)


class ContaForm(forms.ModelForm):
    """Cadastro de conta (F5, 2026-11-28). O saldo de hoje é calculado, não digitado."""

    saldo_inicial = ValorBrasileiroField(
        label="Saldo inicial",
        max_digits=15,
        decimal_places=2,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "campo",
                "inputmode": "decimal",
                "autocomplete": "off",
                "placeholder": "0,00",
            }
        ),
        help_text=(
            "O saldo de partida da conta; o app soma os lançamentos a partir "
            "dele."
        ),
    )

    class Meta:
        model = Conta
        fields = ["nome", "tipo", "saldo_inicial", "ativa", "padrao"]
        labels = {
            "nome": "Nome",
            "tipo": "Tipo",
            "ativa": "Ativa",
            "padrao": "Conta padrão",
        }
        widgets = {
            "nome": forms.TextInput(attrs={"class": "campo"}),
            "tipo": forms.Select(attrs={"class": "campo"}),
            "ativa": forms.CheckboxInput(attrs={"class": "caixa"}),
            "padrao": forms.CheckboxInput(attrs={"class": "caixa"}),
        }
        help_texts = {
            "padrao": (
                "A conta usada pelo lançamento rápido. Só uma pode ser padrão."
            ),
        }

    def clean_saldo_inicial(self):
        valor = self.cleaned_data.get("saldo_inicial")
        return valor if valor is not None else Decimal("0.00")

    def clean(self):
        dados = super().clean()
        if dados.get("padrao") and not dados.get("ativa"):
            raise forms.ValidationError("A conta padrão precisa estar ativa.")
        return dados


class MovimentoCategorizacaoForm(forms.ModelForm):
    """Categoria e descrição de um lançamento importado (2026-11-29).

    Valor, data e conta continuam sendo do banco; o dono só organiza a lista.
    A categoria é limitada às ativas do mesmo tipo do movimento.
    """

    categoria = forms.ModelChoiceField(
        label="Categoria",
        queryset=Categoria.objects.none(),
        widget=forms.Select(attrs={"class": "campo"}),
    )

    class Meta:
        model = Movimento
        fields = ["categoria", "descricao"]
        labels = {"categoria": "Categoria", "descricao": "Descrição"}
        widgets = {
            "descricao": forms.TextInput(attrs={"class": "campo", "maxlength": 120})
        }

    def __init__(self, *args, movimento=None, **kwargs):
        super().__init__(*args, **kwargs)
        if movimento is not None:
            self.fields["categoria"].queryset = Categoria.objects.filter(
                ativa=True, tipo=movimento.tipo
            ).order_by("nome")


class MovimentoRapidoForm(forms.ModelForm):
    data = forms.DateField(
        label="Data",
        required=False,
        initial=timezone.localdate,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            attrs={"class": "campo", "type": "date"}, format="%Y-%m-%d"
        ),
    )
    valor = ValorBrasileiroField(
        label="Valor",
        max_digits=15,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.TextInput(
            attrs={
                "class": "campo",
                "inputmode": "decimal",
                "autocomplete": "off",
                "placeholder": "0,00",
            }
        ),
    )

    class Meta:
        model = Movimento
        # `descricao` é opcional no modelo (blank=True) e por isso não obriga
        # nada: sem ela, a lista cai para o nome da categoria.
        fields = ["data", "valor", "categoria", "descricao"]
        labels = {"categoria": "Categoria", "descricao": "Descrição"}
        widgets = {
            "categoria": forms.Select(attrs={"class": "campo"}),
            "descricao": forms.TextInput(attrs={"class": "campo"}),
        }

    def __init__(self, *args, categorias_prontas=None, **kwargs):
        super().__init__(*args, **kwargs)
        categorias = Categoria.objects.filter(ativa=True)
        # Na edição, a categoria atual continua disponível mesmo se foi desativada
        # depois do lançamento; sem isso, o form obrigaria a trocar de categoria.
        if self.instance.pk and self.instance.categoria_id:
            categorias = Categoria.objects.filter(
                Q(ativa=True) | Q(pk=self.instance.categoria_id)
            )
            categorias_prontas = None
        _opcoes_de_categoria(
            self.fields["categoria"], categorias, lista_pronta=categorias_prontas
        )


class GastoFixoForm(forms.ModelForm):
    """Cadastro do gasto mensal fixo; o previsto do mês nasce dele (2026-11-08)."""

    valor = ValorBrasileiroField(
        label="Valor",
        max_digits=15,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.TextInput(
            attrs={
                "class": "campo",
                "inputmode": "decimal",
                "autocomplete": "off",
                "placeholder": "0,00",
            }
        ),
    )

    class Meta:
        model = GastoFixo
        fields = ["descricao", "valor", "dia_vencimento", "categoria", "ativo"]
        labels = {
            "descricao": "Descrição",
            "dia_vencimento": "Dia do vencimento",
            "categoria": "Categoria",
            "ativo": "Ativo",
        }
        widgets = {
            "descricao": forms.TextInput(attrs={"class": "campo"}),
            "dia_vencimento": forms.NumberInput(
                attrs={
                    "class": "campo",
                    "inputmode": "numeric",
                    "min": 1,
                    "max": 31,
                }
            ),
            "categoria": forms.Select(attrs={"class": "campo"}),
            "ativo": forms.CheckboxInput(attrs={"class": "caixa"}),
        }
        help_texts = {
            "dia_vencimento": "Em mês mais curto, cai no último dia.",
        }

    def __init__(self, *args, categorias_prontas=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["dia_vencimento"].required = True
        categorias = Categoria.objects.filter(
            ativa=True, tipo=TipoValor.DESPESA
        )
        if self.instance.pk and self.instance.categoria_id:
            categorias = Categoria.objects.filter(
                Q(ativa=True, tipo=TipoValor.DESPESA)
                | Q(pk=self.instance.categoria_id)
            )
            categorias_prontas = None
        _opcoes_de_categoria(
            self.fields["categoria"], categorias, lista_pronta=categorias_prontas
        )


class GastoParceladoForm(GastoFixoForm):
    quantidade = forms.IntegerField(
        label="Quantidade de parcelas", min_value=1, initial=1,
        help_text="Para um gasto único, mantenha 1.",
        widget=forms.NumberInput(attrs={"class": "campo", "inputmode": "numeric"}),
    )

    class Meta(GastoFixoForm.Meta):
        fields = ["descricao", "valor", "quantidade", "dia_vencimento", "categoria"]

    def __init__(self, *args, mes, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["valor"].label = "Valor da parcela"
        self.meses_disponiveis = (9999 - mes.year) * 12 + 12 - mes.month

    def clean(self):
        dados = super().clean()
        quantidade = dados.get("quantidade")
        if quantidade and quantidade > self.meses_disponiveis:
            self.add_error("quantidade", "A última parcela ultrapassa o calendário.")
        elif quantidade and len(dados.get("descricao", "") + f" · {quantidade}/{quantidade}") > 120:
            self.add_error("descricao", "Encurte a descrição para caber a numeração das parcelas.")
        return dados


class GastoVariavelForm(GastoFixoForm):
    """Cadastro do gasto mensal variável: valor estimado, dia opcional e check com valor."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.natureza = NaturezaGasto.VARIAVEL
        self.fields["valor"].label = "Valor estimado"
        self.fields["valor"].help_text = (
            "Valor usado no plano do mês até você marcar como pago e informar o valor real."
        )
        self.fields["dia_vencimento"].required = False
        self.fields["dia_vencimento"].label = "Dia do vencimento (opcional)"
        self.fields["dia_vencimento"].help_text = (
            "Deixe em branco se não tiver dia fixo no mês."
        )


class PrevistoAvulsoEdicaoForm(forms.ModelForm):
    """Edição de um gasto parcelado ou pontual (Previsto sem cadastro recorrente)."""

    valor = ValorBrasileiroField(
        label="Valor",
        max_digits=15,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.TextInput(
            attrs={
                "class": "campo",
                "inputmode": "decimal",
                "autocomplete": "off",
                "placeholder": "0,00",
            }
        ),
    )
    vencimento = forms.DateField(
        label="Vencimento",
        required=True,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            attrs={"class": "campo", "type": "date"}, format="%Y-%m-%d"
        ),
    )

    class Meta:
        model = Previsto
        fields = ["descricao", "valor", "vencimento", "categoria"]
        labels = {
            "descricao": "Descrição",
            "vencimento": "Vencimento",
            "categoria": "Categoria",
        }
        widgets = {
            "descricao": forms.TextInput(attrs={"class": "campo"}),
            "categoria": forms.Select(attrs={"class": "campo"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tipo = self.instance.tipo if self.instance.pk else TipoValor.DESPESA
        if self.instance.pk and self.instance.vencimento is None:
            self.fields["vencimento"].required = False
        categorias = Categoria.objects.filter(ativa=True, tipo=tipo)
        if self.instance.pk and self.instance.categoria_id:
            categorias = Categoria.objects.filter(
                Q(ativa=True, tipo=tipo) | Q(pk=self.instance.categoria_id)
            )
        _opcoes_de_categoria(self.fields["categoria"], categorias)


class ValorPagoForm(forms.Form):
    """Valor real informado ao dar check num gasto variável."""

    valor_pago = ValorBrasileiroField(
        label="Valor pago",
        max_digits=15,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.TextInput(
            attrs={
                "class": "campo",
                "inputmode": "decimal",
                "autocomplete": "off",
                "placeholder": "0,00",
            }
        ),
    )


class EntradaFixaForm(forms.ModelForm):
    """Cadastro da entrada mensal fixa; o previsto de receita nasce dele (2026-11-22)."""

    valor = ValorBrasileiroField(
        label="Valor",
        max_digits=15,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.TextInput(
            attrs={
                "class": "campo",
                "inputmode": "decimal",
                "autocomplete": "off",
                "placeholder": "0,00",
            }
        ),
    )

    class Meta:
        model = EntradaFixa
        fields = ["descricao", "valor", "dia_recebimento", "categoria", "ativo"]
        labels = {
            "descricao": "Descrição",
            "dia_recebimento": "Dia do recebimento",
            "categoria": "Categoria",
            "ativo": "Ativo",
        }
        widgets = {
            "descricao": forms.TextInput(attrs={"class": "campo"}),
            "dia_recebimento": forms.NumberInput(
                attrs={
                    "class": "campo",
                    "inputmode": "numeric",
                    "min": 1,
                    "max": 31,
                }
            ),
            "categoria": forms.Select(attrs={"class": "campo"}),
            "ativo": forms.CheckboxInput(attrs={"class": "caixa"}),
        }
        help_texts = {
            "dia_recebimento": "Em mês mais curto, cai no último dia.",
        }

    def __init__(self, *args, categorias_prontas=None, **kwargs):
        super().__init__(*args, **kwargs)
        categorias = Categoria.objects.filter(
            ativa=True, tipo=TipoValor.RECEITA
        )
        if self.instance.pk and self.instance.categoria_id:
            categorias = Categoria.objects.filter(
                Q(ativa=True, tipo=TipoValor.RECEITA)
                | Q(pk=self.instance.categoria_id)
            )
            categorias_prontas = None
        _opcoes_de_categoria(
            self.fields["categoria"], categorias, lista_pronta=categorias_prontas
        )

    def clean_categoria(self):
        """Só categoria de receita: despesa é recusada (decisão de 2026-11-22)."""
        categoria = self.cleaned_data["categoria"]
        if categoria.tipo != TipoValor.RECEITA:
            raise forms.ValidationError("Escolha uma categoria de receita.")
        return categoria


class DestinacaoForm(forms.ModelForm):
    """Cadastro do gasto variável: planejado mensal de uma categoria (2026-11-26)."""

    valor = ValorBrasileiroField(
        label="Valor mensal",
        max_digits=15,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.TextInput(
            attrs={
                "class": "campo",
                "inputmode": "decimal",
                "autocomplete": "off",
                "placeholder": "0,00",
            }
        ),
    )

    class Meta:
        model = Destinacao
        fields = ["categoria", "valor", "ativa"]
        labels = {
            "categoria": "Categoria",
            "valor": "Valor mensal",
            "ativa": "Ativa",
        }
        widgets = {
            "categoria": forms.Select(attrs={"class": "campo"}),
            "ativa": forms.CheckboxInput(attrs={"class": "caixa"}),
        }
        help_texts = {
            "valor": (
                "O gasto variável do mês é a soma dos lançamentos desta categoria, "
                "sem os pagamentos de gasto fixo."
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        categorias = Categoria.objects.filter(
            ativa=True,
            tipo=TipoValor.DESPESA,
            entra_no_gasto=True,
        )
        # Na edição, a categoria atual continua disponível mesmo se foi
        # desativada depois; o plano antigo não pode ficar sem tela.
        if self.instance.pk and self.instance.categoria_id:
            categorias = Categoria.objects.filter(
                Q(
                    ativa=True,
                    tipo=TipoValor.DESPESA,
                    entra_no_gasto=True,
                )
                | Q(pk=self.instance.categoria_id)
            )
        _opcoes_de_categoria(self.fields["categoria"], categorias)

    def clean_categoria(self):
        """Destinação só de despesa ativa que entra no gasto, uma por categoria."""
        categoria = self.cleaned_data["categoria"]
        if categoria.tipo != TipoValor.DESPESA:
            raise forms.ValidationError("Escolha uma categoria de despesa.")
        editando_a_mesma = (
            self.instance.pk and categoria.pk == self.instance.categoria_id
        )
        if not editando_a_mesma:
            if not categoria.ativa:
                raise forms.ValidationError("A categoria está inativa.")
            if not categoria.entra_no_gasto:
                raise forms.ValidationError(
                    "A categoria está fora do gasto do mês."
                )
        iguais = Destinacao.objects.filter(categoria=categoria, ativa=True)
        if self.instance.pk:
            iguais = iguais.exclude(pk=self.instance.pk)
        if iguais.exists():
            raise forms.ValidationError(
                "Já existe um gasto variável ativo para esta categoria."
            )
        return categoria


AJUDA_ENTRA_NO_GASTO = (
    "Desmarque para investimento e outros valores que saem do saldo, "
    "mas não são gasto do mês."
)


class CategoriaForm(forms.ModelForm):
    """Cria categoria (decisão de 2026-11-08: o tipo é escolhido aqui e fica fixo)."""

    class Meta:
        model = Categoria
        fields = ["nome", "tipo", "entra_no_gasto", "ativa"]
        labels = {
            "nome": "Nome",
            "tipo": "Tipo",
            "entra_no_gasto": "Entra no gasto do mês",
            "ativa": "Ativa",
        }
        widgets = {
            "nome": forms.TextInput(attrs={"class": "campo"}),
            "tipo": forms.Select(attrs={"class": "campo"}),
            "entra_no_gasto": forms.CheckboxInput(attrs={"class": "caixa"}),
            "ativa": forms.CheckboxInput(attrs={"class": "caixa"}),
        }
        help_texts = {"entra_no_gasto": AJUDA_ENTRA_NO_GASTO}


class CategoriaEdicaoForm(forms.ModelForm):
    """Edita nome, ativa e 'entra no gasto'; o tipo não muda depois de criada."""

    class Meta:
        model = Categoria
        fields = ["nome", "entra_no_gasto", "ativa"]
        labels = {
            "nome": "Nome",
            "entra_no_gasto": "Entra no gasto do mês",
            "ativa": "Ativa",
        }
        widgets = {
            "nome": forms.TextInput(attrs={"class": "campo"}),
            "entra_no_gasto": forms.CheckboxInput(attrs={"class": "caixa"}),
            "ativa": forms.CheckboxInput(attrs={"class": "caixa"}),
        }
        help_texts = {"entra_no_gasto": AJUDA_ENTRA_NO_GASTO}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.tipo == TipoValor.RECEITA:
            self.fields.pop("entra_no_gasto")

    def clean_nome(self):
        """O tipo fica fora do form; a checagem de duplicidade tem que ser manual.

        Sem isso, renomear para um nome que já existe no mesmo tipo chegaria ao
        banco e estouraria a restrição única em vez de virar erro de campo.
        """
        nome = self.cleaned_data["nome"]
        iguais = Categoria.objects.filter(
            nome=nome, tipo=self.instance.tipo
        ).exclude(pk=self.instance.pk)
        if iguais.exists():
            raise forms.ValidationError(
                "Já existe uma categoria com esse nome e tipo."
            )
        return nome


class TarefaForm(forms.ModelForm):
    """Título, horário opcional e dias da tarefa; o dono vem do perfil visto, nunca do formulário.

    Os dias chegam como lista de strings do CheckboxSelectMultiple e são
    gravados em ordem ISO, sem separador ("12345"). Pelo menos um dia é
    obrigatório: tarefa sem dia nunca apareceria na rotina.
    """

    dias_semana = forms.MultipleChoiceField(
        label="Dias da semana",
        choices=Tarefa.DIAS_DA_SEMANA,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Escolha pelo menos um dia."},
    )

    class Meta:
        model = Tarefa
        fields = ["titulo", "horario", "dias_semana"]
        labels = {"titulo": "Tarefa", "horario": "Horário (opcional)"}
        widgets = {
            "titulo": forms.TextInput(
                attrs={
                    "class": "campo",
                    "autocomplete": "off",
                    "placeholder": "Ex.: tomar água",
                }
            ),
            "horario": forms.TimeInput(
                format="%H:%M",
                attrs={"class": "campo", "type": "time"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["dias_semana"] = sorted(self.instance.dias, key=int)
        for nome in ("horario", "dias_semana"):
            campo = self[nome]
            if campo.errors:
                campo.field.widget.attrs["aria-describedby"] = (
                    f"{campo.auto_id}_error"
                )

    def clean_dias_semana(self):
        """Normaliza a lista escolhida para a string ordenada do modelo."""
        return "".join(sorted(self.cleaned_data["dias_semana"], key=int))


class NomePerfilForm(forms.Form):
    """Nome curto exibido no seletor e nas mensagens da rotina (salva em first_name)."""

    nome = forms.CharField(
        label="Nome de exibição",
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "campo",
                "autocomplete": "given-name",
                "placeholder": "Ex.: Vinícius",
            }
        ),
        error_messages={"required": "Informe um nome de exibição."},
    )

    def clean_nome(self):
        nome = self.cleaned_data["nome"].strip()
        if not nome:
            raise forms.ValidationError("Informe um nome de exibição.")
        return nome


class MetaAnualForm(forms.ModelForm):
    """Título e descrição opcional da meta anual; dono e ano vêm do perfil/ano selecionado."""

    class Meta:
        model = MetaAnual
        fields = ["titulo", "descricao"]
        labels = {
            "titulo": "Meta",
            "descricao": "Descrição (opcional)",
        }
        widgets = {
            "titulo": forms.TextInput(
                attrs={
                    "class": "campo",
                    "autocomplete": "off",
                    "placeholder": "Ex.: ler 12 livros",
                }
            ),
            "descricao": forms.Textarea(
                attrs={
                    "class": "campo",
                    "rows": 2,
                    "placeholder": "Ex.: um por mês, anotar os principais pontos",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nome in ("titulo", "descricao"):
            campo = self[nome]
            if campo.errors:
                campo.field.widget.attrs["aria-describedby"] = (
                    f"{campo.auto_id}_error"
                )
