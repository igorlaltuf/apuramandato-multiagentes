-- Execute no projeto Supabase escolhido; nenhuma credencial é armazenada neste arquivo.
SET search_path = public, extensions;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS public.mapa_documents (
 id text PRIMARY KEY,
 content text NOT NULL,
 metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
 embedding vector(1536) NOT NULL
);
ALTER TABLE public.mapa_documents ENABLE ROW LEVEL SECURITY;
-- A aplicação usa chave de serviço no backend. Nenhuma chave fica no navegador.
CREATE OR REPLACE FUNCTION public.match_documents(
 query_embedding vector(1536), match_count int DEFAULT 3, filter jsonb DEFAULT '{}'::jsonb
) RETURNS TABLE (id text, content text, metadata jsonb, similarity double precision)
LANGUAGE sql STABLE SET search_path = public, extensions AS $$
 SELECT d.id,d.content,d.metadata,1-(d.embedding <=> query_embedding)
 FROM public.mapa_documents d WHERE d.metadata @> filter
 ORDER BY d.embedding <=> query_embedding LIMIT LEAST(GREATEST(match_count,1),20);
$$;
REVOKE ALL ON FUNCTION public.match_documents(vector,int,jsonb) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.match_documents(vector,int,jsonb) TO service_role;
