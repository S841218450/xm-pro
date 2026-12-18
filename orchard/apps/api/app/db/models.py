"""全量 ORM 模型注册入口。

用途：Alembic env 与测试 create_all 都从这里 import，保证所有表都能被发现。
新增业务模型后必须同步在这里 import，否则迁移与测试会漏表。
"""

from app.db.base import Base  # noqa: F401
from app.modules.auth import models as _auth_models  # noqa: F401
from app.modules.decision import models as _decision_models  # noqa: F401
from app.modules.masterdata import models as _masterdata_models  # noqa: F401
from app.modules.media import models as _media_models  # noqa: F401
from app.modules.production import models as _production_models  # noqa: F401
from app.modules.sales import models as _sales_models  # noqa: F401
from app.modules.system import models as _system_models  # noqa: F401

__all__ = ["Base"]
