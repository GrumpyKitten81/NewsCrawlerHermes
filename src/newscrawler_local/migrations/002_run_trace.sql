CREATE TABLE run_trace(
  run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  article_id TEXT NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
  version_id TEXT,
  source_id TEXT NOT NULL REFERENCES sources(id),
  stage TEXT NOT NULL CHECK(stage IN ('fetch','screening','curation','terminal')),
  outcome TEXT NOT NULL,
  reason TEXT,
  detail_json TEXT,
  created_at TEXT NOT NULL,
  PRIMARY KEY(run_id,article_id,stage)
);
CREATE INDEX trace_article ON run_trace(article_id,stage,created_at);
CREATE INDEX trace_run ON run_trace(run_id,stage,outcome);
