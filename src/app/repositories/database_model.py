from sqlalchemy import Column, ForeignKey, Integer, JSON, String, TIMESTAMP, Text, text, DECIMAL
from sqlalchemy.dialects.mysql import TINYINT
from sqlalchemy.orm import relationship
from src.app.database.database import Base


class PerformanceTasks(Base):
    __tablename__ = "performance_tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    configuration_id = Column(ForeignKey("performance_configurations.id"), index=True)
    menu_id = Column(ForeignKey("e2e_menu.id"), index=True)
    url = Column(String(255), nullable=False)
    device = Column(String(255), nullable=False)
    categories = Column(JSON, nullable=False)
    locale = Column(String(255), nullable=False)
    status = Column(String(255), nullable=False)
    created_at = Column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP"))
    updated_at = Column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"))
    error_message = Column(String, nullable=True)
    report_path = Column(String(255), nullable=True)
    account_features = Column(JSON, nullable=False)
    alarm_features = Column(JSON, nullable=True)
    app_code = Column(String(255), nullable=False)
    task_type = Column(String(255), nullable=True)


class PerformanceReports(Base):
    __tablename__ = "performance_reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(ForeignKey("performance_tasks.id", ondelete="SET NULL"), index=True)
    configuration_id = Column(ForeignKey("performance_configurations.id"), index=True)
    task_status = Column(String(255), nullable=False)
    url = Column(String(255), nullable=False)
    menu_id = Column(ForeignKey("e2e_menu.id"), index=True)
    app_code = Column(String(255), nullable=False)
    device = Column(String(255), nullable=False)
    categories = Column(JSON, nullable=False)
    locale = Column(String(255), nullable=False)
    performance_score = Column(DECIMAL(5,2), nullable=True)
    accessibility_score = Column(DECIMAL(5,2), nullable=True)
    best_practices_score = Column(DECIMAL(5,2), nullable=True)
    seo_score = Column(DECIMAL(5,2), nullable=True)
    report_path = Column(String(255), nullable=True)
    report_data = Column(JSON, nullable=False)
    created_at = Column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP"))
    deleted_at = Column(TIMESTAMP,nullable=True)
    api_data = Column(JSON, nullable=True)

class PerformanceConfigurations(Base):
    __tablename__ = "performance_configurations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, unique=True)
    business_name = Column(String(255), nullable=False, index=True, unique=True)
    open_id = Column(String(255), nullable=False, index=True)
    cron = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    app_code = Column(String(255), nullable=False, index=True)
    features = Column(JSON, nullable=False)  #保留特性字段作为扩展
    is_active = Column(TINYINT(1), server_default=text("'1'"))
    created_at = Column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP"))
    updated_at = Column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"))
    deleted_at = Column(TIMESTAMP, nullable=True)
    

class E2eMenu(Base):
    __tablename__ = 'e2e_menu'

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False, unique=True)
    parent_id = Column(ForeignKey('e2e_menu.id', ondelete='CASCADE'), index=True)
    path = Column(String(255))
    component = Column(String(255))
    app_code = Column(String(255))
    sort_order = Column(Integer, server_default=text("'0'"))
    is_active = Column(TINYINT(1), server_default=text("'1'"))
    created_at = Column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP"))
    updated_at = Column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"))
    deleted_at = Column(TIMESTAMP)
    parent = relationship('E2eMenu', remote_side=[id])
    

class E2eAccount(Base):
    __tablename__ = 'e2e_account'

    id = Column(Integer, primary_key=True)
    account_title = Column(String(255), nullable=False, unique=True)
    account_features = Column(JSON)
    base_url = Column(String(255))
    app_code = Column(String(255))
    is_active = Column(TINYINT(1), server_default=text("'1'"))
    created_at = Column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP"))
    updated_at = Column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"))
    deleted_at = Column(TIMESTAMP)





