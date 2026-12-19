"""Uma correção de schema, sem repetir erros de serviço ou vetos editoriais."""

from langchain_core.exceptions import OutputParserException
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError


def reliable_structured(chat, schema):
    runnable = chat.with_structured_output(schema)

    def invoke(prompt):
        current = prompt
        for attempt in range(2):
            try:
                # Each attempt is an observable child span. Schema validation is
                # inside that span; no invalid payload is copied into feedback.
                def call(value):
                    return schema.model_validate(runnable.invoke(value))

                return RunnableLambda(call, name=f"{schema.__name__}_attempt_{attempt + 1}").invoke(current)
            except (ValidationError, OutputParserException):
                if attempt == 1:
                    raise
                feedback = (
                    "A resposta anterior violou o contrato de saída estruturada. "
                    f"Retome o pedido original e retorne somente uma instância válida de {schema.__name__}. "
                    "Confira campos obrigatórios, tipos, enumerações e consistência entre os campos. "
                    "Não acrescente fatos nem altere as evidências para satisfazer o contrato."
                )
                current = (
                    prompt + "\n\n" + feedback
                    if isinstance(prompt, str)
                    else [*prompt, HumanMessage(content=feedback)]
                )
        raise AssertionError("Orçamento de tentativas excedido")

    return RunnableLambda(invoke, name=f"{schema.__name__}_bounded_schema_retry")
