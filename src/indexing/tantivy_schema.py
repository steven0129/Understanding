from __future__ import annotations


def build_readwise_schema():
    import tantivy

    schema_builder = tantivy.SchemaBuilder()
    schema_builder.add_integer_field("doc_id", stored=True)
    schema_builder.add_text_field("external_id", stored=True, tokenizer_name="raw")
    schema_builder.add_text_field("source", stored=True, tokenizer_name="raw")
    schema_builder.add_text_field("title", stored=True)
    schema_builder.add_text_field("author", stored=True)
    schema_builder.add_text_field("url", stored=True, tokenizer_name="raw")
    schema_builder.add_text_field("content", stored=True)
    schema_builder.add_text_field("token_terms", stored=True)
    return schema_builder.build()
