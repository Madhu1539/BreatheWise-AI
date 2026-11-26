"""Initial schema — all tables, extensions, indexes, partitions.

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00
"""
from __future__ import annotations
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
import geoalchemy2

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    try:
        op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    except Exception:
        pass
    try:
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    except Exception:
        pass
    try:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    except Exception:
        pass

    op.create_table("users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("name", sa.String(255), nullable=True),
        sa.Column("password_hash", sa.Text, nullable=True),
        sa.Column("auth_provider", sa.String(50), nullable=False, server_default="email"),
        sa.Column("preferred_language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("auth_provider IN ('email', 'google')", name="users_auth_provider_check"),
        sa.CheckConstraint("preferred_language IN ('en', 'hi')", name="users_preferred_language_check"),
        sa.UniqueConstraint("email", name="users_email_unique"),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table("households",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("lat", sa.Numeric(9, 6), nullable=True),
        sa.Column("lon", sa.Numeric(9, 6), nullable=True),
        sa.Column("geom", geoalchemy2.Geography("POINT", srid=4326), nullable=True),
        sa.Column("floor_number", sa.Integer, nullable=True),
        sa.Column("building_type", sa.String(50), nullable=True),
        sa.Column("ventilation_type", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )
    op.create_index("ix_households_geom", "households", ["geom"], postgresql_using="gist")

    op.create_table("household_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("household_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("households.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("age_group", sa.String(20), nullable=False),
        sa.Column("sensitive_conditions", postgresql.ARRAY(sa.Text), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("age_group IN ('infant','child','adult','elderly')", name="hm_age_group_check"),
    )

    op.create_table("saved_places",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("household_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("households.id", ondelete="CASCADE"), nullable=False),
        sa.Column("label", sa.String(50), nullable=False),
        sa.Column("lat", sa.Numeric(9, 6), nullable=False),
        sa.Column("lon", sa.Numeric(9, 6), nullable=False),
        sa.Column("geom", geoalchemy2.Geography("POINT", srid=4326), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("label IN ('home','work','school','other')", name="sp_label_check"),
    )

    op.create_table("home_devices",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("household_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("households.id", ondelete="CASCADE"), nullable=False),
        sa.Column("device_type", sa.String(50), nullable=False),
        sa.Column("brand_model", sa.String(100), nullable=True),
        sa.Column("cadr_m3_per_hr", sa.Numeric(8, 2), nullable=True),
        sa.Column("room_area_m2", sa.Numeric(8, 2), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("device_type IN ('air_purifier','ac_with_filter','exhaust_fan','other')", name="hd_type_check"),
    )

    op.create_table("mobility_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("household_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("households.id", ondelete="CASCADE"), nullable=False),
        sa.Column("commute_mode", sa.String(50), nullable=False),
        sa.Column("commute_duration_min", sa.Integer, nullable=True),
        sa.Column("owns_vehicle", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("vehicle_type", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("commute_mode IN ('walk','cycle','auto','bus','metro','car','bike','wfh')", name="mp_mode_check"),
    )

    op.create_table("data_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("base_url", sa.Text, nullable=True),
        sa.Column("requires_key", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("key_env_var", sa.String(100), nullable=True),
        sa.Column("rate_limit_per_min", sa.Integer, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("last_successful_fetch", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )

    op.create_table("stations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("data_source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("data_sources.id"), nullable=False),
        sa.Column("external_id", sa.String(100), nullable=False),
        sa.Column("name", sa.String(200), nullable=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("state", sa.String(100), nullable=True),
        sa.Column("lat", sa.Numeric(9, 6), nullable=False),
        sa.Column("lon", sa.Numeric(9, 6), nullable=False),
        sa.Column("geom", geoalchemy2.Geography("POINT", srid=4326), nullable=False),
        sa.Column("tier", sa.String(20), nullable=False, server_default="standard"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("data_source_id", "external_id", name="stations_source_external_unique"),
        sa.CheckConstraint("tier IN ('reference','standard','forecast')", name="stations_tier_check"),
    )
    op.create_index("ix_stations_geom", "stations", ["geom"], postgresql_using="gist")

    op.execute("""
        CREATE TABLE air_readings (
            id UUID NOT NULL DEFAULT uuid_generate_v4(),
            station_id UUID NOT NULL REFERENCES stations(id),
            observed_at TIMESTAMPTZ NOT NULL,
            pm25 NUMERIC(8,2), pm10 NUMERIC(8,2), no2 NUMERIC(8,2),
            o3 NUMERIC(8,2), co NUMERIC(8,2), so2 NUMERIC(8,2),
            naqi INTEGER, naqi_category VARCHAR(30),
            quality_flag VARCHAR(30) NOT NULL DEFAULT 'VALID',
            raw_data JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            PRIMARY KEY (id, observed_at)
        ) PARTITION BY RANGE (observed_at)
    """)
    op.execute("CREATE INDEX ix_air_readings_station_observed ON air_readings (station_id, observed_at DESC)")

    op.execute("""
        DO $$
        DECLARE start_date DATE := DATE_TRUNC('month', NOW()); p DATE; n TEXT;
        BEGIN
          FOR i IN 0..3 LOOP
            p := start_date + (i * INTERVAL '1 month');
            n := 'air_readings_' || TO_CHAR(p, 'YYYY_MM');
            EXECUTE format('CREATE TABLE IF NOT EXISTS %I PARTITION OF air_readings FOR VALUES FROM (%L) TO (%L)',
              n, p, p + INTERVAL '1 month');
          END LOOP;
        END $$;
    """)

    op.create_table("air_forecasts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("lat", sa.Numeric(9, 6), nullable=False),
        sa.Column("lon", sa.Numeric(9, 6), nullable=False),
        sa.Column("forecast_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pm25", sa.Numeric(8, 2), nullable=True),
        sa.Column("pm10", sa.Numeric(8, 2), nullable=True),
        sa.Column("naqi", sa.Integer, nullable=True),
        sa.Column("naqi_category", sa.String(30), nullable=True),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )

    op.create_table("weather_readings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("lat", sa.Numeric(9, 6), nullable=False),
        sa.Column("lon", sa.Numeric(9, 6), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("temperature_c", sa.Numeric(5, 2), nullable=True),
        sa.Column("humidity_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("wind_speed_ms", sa.Numeric(5, 2), nullable=True),
        sa.Column("wind_direction_deg", sa.Integer, nullable=True),
        sa.Column("precipitation_mm", sa.Numeric(6, 2), nullable=True),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )

    op.create_table("guidance_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("source_name", sa.String(200), nullable=False),
        sa.Column("source_url", sa.Text, nullable=True),
        sa.Column("document_type", sa.String(50), nullable=False),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("effective_from", sa.Date, nullable=False),
        sa.Column("effective_until", sa.Date, nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("content_hash", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("document_type IN ('guideline','myth_bust','advisory','research_summary')", name="gd_type_check"),
        sa.CheckConstraint("status IN ('active','archived','pending_review')", name="gd_status_check"),
        sa.CheckConstraint("language IN ('en','hi')", name="gd_language_check"),
    )

    op.execute("""
        CREATE TABLE guidance_chunks (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            document_id UUID NOT NULL REFERENCES guidance_documents(id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            content_hi TEXT,
            token_count INTEGER,
            section_title TEXT,
            tags TEXT[] NOT NULL DEFAULT '{}',
            embedding VECTOR(1536),
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE(document_id, chunk_index)
        )
    """)
    op.execute("CREATE INDEX ix_guidance_chunks_doc ON guidance_chunks (document_id)")
    op.execute("""
        CREATE INDEX ix_guidance_chunks_embedding ON guidance_chunks
        USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)
    """)

    op.create_table("impact_parameters",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("parameter_key", sa.String(100), nullable=False),
        sa.Column("value", postgresql.JSONB, nullable=False),
        sa.Column("unit", sa.String(50), nullable=True),
        sa.Column("source_citation", sa.Text, nullable=False),
        sa.Column("version", sa.String(50), nullable=False),
        sa.Column("effective_from", sa.Date, nullable=False),
        sa.Column("reviewed_by", sa.String(100), nullable=True),
        sa.UniqueConstraint("parameter_key", "version", name="ip_key_version_unique"),
    )

    op.create_table("action_catalog",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("cost_tier", sa.String(20), nullable=True),
        sa.Column("effort", sa.String(20), nullable=True),
        sa.Column("applicability_rules", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("impact_model_key", sa.String(100), nullable=True),
        sa.Column("guidance_chunk_ids", postgresql.ARRAY(postgresql.UUID(as_uuid=True)), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("category IN ('ROUTINE','INDOOR','SUSTAINABLE','COMMUNITY')", name="ac_cat_check"),
        sa.CheckConstraint("cost_tier IN ('zero','low','medium','high')", name="ac_cost_check"),
        sa.CheckConstraint("effort IN ('minimal','low','medium','high')", name="ac_effort_check"),
    )

    op.create_table("plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("household_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("households.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_type", sa.String(20), nullable=False),
        sa.Column("plan_date", sa.Date, nullable=True),
        sa.Column("naqi_at_generation", sa.Integer, nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("plan_type IN ('daily','weekly')", name="plans_type_check"),
        sa.CheckConstraint("status IN ('active','completed','expired')", name="plans_status_check"),
    )
    op.create_index("ix_plans_household_id", "plans", ["household_id"])

    op.create_table("plan_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("plan_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("action_catalog.id"), nullable=False),
        sa.Column("priority_rank", sa.Integer, nullable=False),
        sa.Column("rationale", sa.Text, nullable=True),
        sa.Column("impact_estimate", postgresql.JSONB, nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_plan_items_plan_id", "plan_items", ["plan_id"])

    op.create_table("impact_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("household_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("households.id", ondelete="CASCADE"), nullable=False),
        sa.Column("calculation_type", sa.String(50), nullable=False),
        sa.Column("input_snapshot", postgresql.JSONB, nullable=False),
        sa.Column("output_snapshot", postgresql.JSONB, nullable=False),
        sa.Column("engine_version", sa.String(50), nullable=False),
        sa.Column("parameter_version", sa.String(50), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )

    op.create_table("alert_subscriptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("naqi_threshold", sa.Integer, nullable=False),
        sa.Column("lat", sa.Numeric(9, 6), nullable=False),
        sa.Column("lon", sa.Numeric(9, 6), nullable=False),
        sa.Column("notification_channels", postgresql.ARRAY(sa.Text), nullable=False, server_default="{}"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("naqi_threshold BETWEEN 1 AND 500", name="as_threshold_check"),
    )

    op.create_table("conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )

    op.create_table("messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("intent_type", sa.String(30), nullable=True),
        sa.Column("retrieved_chunk_ids", postgresql.ARRAY(postgresql.UUID(as_uuid=True)), nullable=True),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("token_count", sa.Integer, nullable=True),
        sa.Column("latency_ms", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("role IN ('user','assistant','system')", name="msg_role_check"),
    )
    op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])

    op.create_table("community_groups",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("creator_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("member_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )

    op.create_table("community_group_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("group_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("community_groups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="member"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("group_id", "user_id", name="cgm_unique"),
        sa.CheckConstraint("role IN ('admin','member')", name="cgm_role_check"),
    )

    op.create_table("community_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("group_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("community_groups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("action_date", sa.Date, nullable=True),
        sa.Column("participant_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="planned"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("status IN ('planned','active','completed','cancelled')", name="ca_status_check"),
    )


def downgrade() -> None:
    for t in ["community_actions","community_group_members","community_groups",
              "messages","conversations","alert_subscriptions","impact_logs",
              "plan_items","plans","action_catalog","impact_parameters",
              "weather_readings","air_forecasts","data_sources","mobility_profiles",
              "home_devices","saved_places","household_members","households","users"]:
        try:
            op.drop_table(t)
        except Exception:
            pass
    op.execute("DROP TABLE IF EXISTS guidance_chunks")
    op.drop_table("guidance_documents")
    op.execute("DROP TABLE IF EXISTS air_readings")
    op.drop_table("stations")
    op.execute("DROP EXTENSION IF EXISTS vector")
    op.execute("DROP EXTENSION IF EXISTS postgis")
    op.execute('DROP EXTENSION IF EXISTS "uuid-ossp"')

