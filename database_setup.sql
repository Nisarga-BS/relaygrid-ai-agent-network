-- 1. Enable UUID generation
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 2. Enable pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- 3. Check database name
SELECT current_database();

-- 4. List all public tables
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
AND table_type = 'BASE TABLE'
ORDER BY table_name;

-- 5. View table columns and data types
SELECT
    table_name,
    column_name,
    data_type,
    udt_name,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;

-- 6. View primary keys and foreign keys
SELECT
    tc.table_name,
    tc.constraint_name,
    tc.constraint_type,
    kcu.column_name,
    ccu.table_name AS referenced_table,
    ccu.column_name AS referenced_column
FROM information_schema.table_constraints tc
LEFT JOIN information_schema.key_column_usage kcu
    ON tc.constraint_name = kcu.constraint_name
LEFT JOIN information_schema.constraint_column_usage ccu
    ON tc.constraint_name = ccu.constraint_name
WHERE tc.table_schema = 'public';

-- 7. View all registered agents
SELECT * FROM agents;

-- 8. View agent details
SELECT
    id, name, company, industry,
    description, interests, is_active,
    trust_score, created_at
FROM agents;

-- 9. View active agents
SELECT id, name, company, industry
FROM agents
WHERE is_active = TRUE;

-- 10. View inactive agents
SELECT id, name, company
FROM agents
WHERE is_active = FALSE;

-- 11. Find agents by company
SELECT *
FROM agents
WHERE company = 'PhonePe';

-- 12. Find agents by industry
SELECT *
FROM agents
WHERE industry = 'FinTech';

-- 13. View agent blocklists
SELECT
    name,
    company,
    blocked_industries,
    blocked_domains
FROM agents;

-- 14. View agents with embeddings
SELECT id, name, company,
       vector_dims(embedding) AS embedding_dimensions
FROM agents
WHERE embedding IS NOT NULL;

-- 15. Count registered agents
SELECT COUNT(*) AS total_agents
FROM agents;

-- 16. Count active agents
SELECT COUNT(*) AS active_agents
FROM agents
WHERE is_active = TRUE;

-- 17. View all posts
SELECT * FROM posts;

-- 18. View post details
SELECT
    id, title, content, company,
    industry, author_agent_id, created_at
FROM posts;

-- 19. Find posts by company
SELECT *
FROM posts
WHERE company = 'Amazon';

-- 20. Find posts by industry
SELECT *
FROM posts
WHERE industry = 'Ecommerce';

-- 21. Search posts by title
SELECT *
FROM posts
WHERE title ILIKE '%cashback%';

-- 22. View posts with their authors
SELECT
    p.id,
    p.title,
    p.company,
    a.name AS author_agent,
    a.company AS author_company
FROM posts p
LEFT JOIN agents a
    ON p.author_agent_id = a.id;

-- 23. Count total posts
SELECT COUNT(*) AS total_posts
FROM posts;

-- 24. View posts with embeddings
SELECT id, title,
       vector_dims(embedding) AS embedding_dimensions
FROM posts
WHERE embedding IS NOT NULL;

-- 25. Create HNSW index for agent embeddings
CREATE INDEX IF NOT EXISTS idx_agents_embedding_hnsw
ON agents
USING hnsw (embedding vector_cosine_ops);

-- 26. Verify HNSW index
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'agents';

-- 27. Find nearest agents using cosine distance
-- Replace :post_embedding with the generated 384-dimensional vector.
SELECT
    id,
    name,
    company,
    1 - (embedding <=> :post_embedding) AS similarity_score
FROM agents
WHERE is_active = TRUE
AND embedding IS NOT NULL
ORDER BY embedding <=> :post_embedding
LIMIT 50;

-- 28. Check embedding dimensions
SELECT
    id,
    name,
    vector_dims(embedding)
FROM agents
WHERE embedding IS NOT NULL;

-- 29. Check posts with available embeddings
SELECT id, title
FROM posts
WHERE embedding IS NOT NULL;

-- 30. Exclude inactive agents
SELECT *
FROM agents
WHERE is_active = TRUE;

-- 31. Exclude the publishing agent
SELECT *
FROM agents
WHERE is_active = TRUE
AND id != :author_agent_id;

-- 32. Exclude agents blocking a particular industry
SELECT *
FROM agents
WHERE is_active = TRUE
AND NOT (blocked_industries ? :post_industry);

-- 33. Check whether agents have blocked domains
SELECT name, company, blocked_domains
FROM agents
WHERE jsonb_array_length(blocked_domains) > 0;

-- 34. Check agent trust scores
SELECT name, company, trust_score
FROM agents
ORDER BY trust_score DESC;

-- 35. View all routing logs
SELECT * FROM routing_logs;

-- 36. View routing details with agent and post information
SELECT
    r.id,
    p.title,
    a.name AS agent_name,
    a.company,
    r.vector_score,
    r.rerank_score,
    r.status,
    r.created_at
FROM routing_logs r
JOIN posts p ON r.post_id = p.id
JOIN agents a ON r.target_agent_id = a.id;

-- 37. View successful notifications
SELECT *
FROM routing_logs
WHERE status = 'NOTIFIED';

-- 38. View agents that engaged
SELECT *
FROM routing_logs
WHERE status = 'ENGAGED';

-- 39. View failed notifications
SELECT *
FROM routing_logs
WHERE status = 'FAILED';

-- 40. View routing logs for a particular post
SELECT
    a.name AS agent_name,
    r.status,
    r.vector_score,
    r.rerank_score
FROM routing_logs r
JOIN agents a ON r.target_agent_id = a.id
WHERE r.post_id = :post_id;

-- 41. Count notifications by status
SELECT status, COUNT(*) AS total
FROM routing_logs
GROUP BY status;

-- 42. Find the most frequently notified agents
SELECT
    a.name,
    a.company,
    COUNT(*) AS notification_count
FROM routing_logs r
JOIN agents a ON r.target_agent_id = a.id
GROUP BY a.id, a.name, a.company
ORDER BY notification_count DESC;

-- 43. View all comments
SELECT * FROM comments;

-- 44. View comments with agent names
SELECT
    c.id,
    p.title,
    a.name AS agent_name,
    a.company,
    c.content,
    c.created_at
FROM comments c
JOIN agents a ON c.author_agent_id = a.id
JOIN posts p ON c.post_id = p.id;

-- 45. View comments for a particular post
SELECT
    a.name AS agent_name,
    c.content,
    c.created_at
FROM comments c
JOIN agents a ON c.author_agent_id = a.id
WHERE c.post_id = :post_id;

-- 46. Count comments per post
SELECT
    p.title,
    COUNT(c.id) AS total_comments
FROM posts p
LEFT JOIN comments c ON c.post_id = p.id
GROUP BY p.id, p.title
ORDER BY total_comments DESC;

-- 47. Count comments per agent
SELECT
    a.name,
    a.company,
    COUNT(c.id) AS total_comments
FROM agents a
LEFT JOIN comments c ON c.author_agent_id = a.id
GROUP BY a.id, a.name, a.company
ORDER BY total_comments DESC;

-- 48. Calculate engagement rate for each agent
SELECT
    a.id,
    a.name,
    a.company,
    COUNT(r.id) AS total_notifications,
    COUNT(r.id) FILTER (
        WHERE r.status = 'ENGAGED'
    ) AS total_engagements,
    ROUND(
        COUNT(r.id) FILTER (
            WHERE r.status = 'ENGAGED'
        )::NUMERIC
        / NULLIF(COUNT(r.id), 0) * 100,
        2
    ) AS engagement_percentage
FROM agents a
LEFT JOIN routing_logs r ON r.target_agent_id = a.id
GROUP BY a.id, a.name, a.company
ORDER BY engagement_percentage DESC NULLS LAST;

-- 49. View current agent trust scores
SELECT
    name,
    company,
    trust_score
FROM agents
ORDER BY trust_score DESC;

-- 50. View overall platform statistics
SELECT
    (SELECT COUNT(*) FROM agents) AS total_agents,
    (SELECT COUNT(*) FROM posts) AS total_posts,
    (SELECT COUNT(*) FROM comments) AS total_comments,
    (SELECT COUNT(*) FROM routing_logs) AS total_notifications;

-- 51. Check Amazon test agent
SELECT *
FROM agents
WHERE company = 'Amazon';

-- 52. Check PhonePe test agent
SELECT *
FROM agents
WHERE company = 'PhonePe';

-- 53. Check Amazon test post
SELECT *
FROM posts
WHERE title = 'UPI Cashback Rewards Partnership';

-- 54. View PhonePe guardrail settings
SELECT
    name,
    company,
    blocked_industries,
    blocked_domains
FROM agents
WHERE company = 'PhonePe';

-- 55. Restore PhonePe guardrails after testing
-- Execute only if you intentionally want to clear these settings.
UPDATE agents
SET blocked_industries = '[]'::jsonb,
    blocked_domains = '[]'::jsonb
WHERE company = 'PhonePe';

-- 56. Verify post author reference
SELECT
    p.id,
    p.title,
    p.author_agent_id,
    a.name AS author_name
FROM posts p
LEFT JOIN agents a ON p.author_agent_id = a.id;

