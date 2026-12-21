import os
import sys
import tempfile

# Thư mục dữ liệu tạm cho toàn bộ phiên kiểm thử (phải đặt trước khi import smartshuffle.service)
os.environ.setdefault("SMARTSHUFFLE_DATA", tempfile.mkdtemp(prefix="ss-test-"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
