"""番遇的离线数据工具。与在线服务分开，避免导入时加载旧库。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "database"
CACHE = DATABASE / "cache"
DB = DATABASE / "animatch.db"
