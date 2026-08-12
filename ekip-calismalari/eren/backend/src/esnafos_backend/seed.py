"""Stable plan definitions required by workspace registration."""

from sqlmodel import Session

from .models import PlanDefinition

PLAN_DEFINITIONS = (
    {
        "code": "free",
        "name": "Ücretsiz",
        "is_premium": False,
        "product_limit": 10,
        "monthly_campaign_recommendation_limit": 8,
        "monthly_image_analysis_limit": 3,
        "product_image_storage_limit_bytes": 100 * 1024 * 1024,
        "product_image_version_limit": 30,
        "hourly_product_image_upload_limit": 20,
        "active_qr_campaign_limit": 1,
        "team_member_limit": 2,
        "history_days": 30,
    },
    {
        "code": "premium",
        "name": "Premium",
        "is_premium": True,
        "product_limit": 100,
        "monthly_campaign_recommendation_limit": 200,
        "monthly_image_analysis_limit": 100,
        "product_image_storage_limit_bytes": 5 * 1024 * 1024 * 1024,
        "product_image_version_limit": 300,
        "hourly_product_image_upload_limit": 200,
        "active_qr_campaign_limit": 20,
        "team_member_limit": 10,
        "history_days": None,
    },
)


def seed_plans(session: Session) -> None:
    dialect_name = session.get_bind().dialect.name
    if dialect_name in {"postgresql", "sqlite"}:
        if dialect_name == "postgresql":
            from sqlalchemy.dialects.postgresql import insert
        else:
            from sqlalchemy.dialects.sqlite import insert

        for definition in PLAN_DEFINITIONS:
            update_values = {
                key: value for key, value in definition.items() if key != "code"
            }
            statement = insert(PlanDefinition).values(**definition)
            statement = statement.on_conflict_do_update(
                index_elements=[PlanDefinition.code],
                set_=update_values,
            )
            session.execute(statement)
        session.commit()
        return

    changed = False
    for definition in PLAN_DEFINITIONS:
        code = str(definition["code"])
        plan = session.get(PlanDefinition, code)
        if plan is None:
            session.add(PlanDefinition.model_validate(definition))
            changed = True
            continue

        for field_name, expected_value in definition.items():
            if field_name == "code":
                continue
            if getattr(plan, field_name) != expected_value:
                setattr(plan, field_name, expected_value)
                changed = True
        session.add(plan)
    if changed:
        session.commit()
