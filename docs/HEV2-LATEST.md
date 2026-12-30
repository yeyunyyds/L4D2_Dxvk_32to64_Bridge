# HEV2 实时状态通道

在 Win32 游戏侧生产者和 x64 Host 插件中包含 `plugins/host/hev2_latest.h`，使用 C++17。两端同时更新。支持同一 Windows 会话内的受信任插件，采用默认进程安全描述符。映射允许写入，插件间没有安全隔离。

## 有序消息与最新值

与 Draw 顺序绑定的相机矩阵、资源标记仍使用 `IStream::Submit`。鼠标方向等只关心最新值的数据使用独立映射。每个生产者和主题创建一个 Publisher。双方先约定非零 channel、标识端点公告的独立 type，以及 payload 的 schema 版本。多个订阅方可以在清单中为同一 channel 使用共享路由，例如 `+42`。Host 订阅插件申请 `LDB_CAP_ORDERED`。

在渲染生产线程通过设备 QueryInterface 取得 `ldb_extension::IStream`。保持 Publisher 存活，渲染线程初始化一次。

```cpp
ldb_extension::latest::Publisher input;
bool start(ldb_extension::IStream& stream) {
  return stream.Activate(ldb_extension::Version)==S_OK &&
         input.create(42,7,1) && input.announce(stream)==S_OK;
}
```

公告只发送一次 32 字节 Endpoint，提交成功表示已进入有序队列。单独输入线程随后调用 `input.publish(data, bytes)`。每次发送 1 至 1024 字节，数据中不允许存放指针或本地句柄。更新不调用 Device FIFO，无需等待消费者。

在 Host 的 onMessage 内完成映射。用消息的 deviceId、deviceGeneration、channel 区分实例。不要保存消息指针。

```cpp
ldb_extension::latest::Reader input;
bool connectInput(const LDBMessageV2& m) {
  return m.channel==42 && m.type==7 &&
         input.open(m.channel,m.type,1,m.data,m.bytes);
}
```

显示线程单次调用 `input.read(snapshot)`。返回 false 时快照保持不变，可能尚无数据或读写重叠。成功时检查 bytes、sequence 和 qpc。sequence 从 1 开始，在同一映射内递增，重复读取可能相同，允许跳号。qpc 来自生产端 QueryPerformanceCounter。映射在生产者退出后仍可能存在，消费者须按业务设定最大允许数据年龄并丢弃陈旧值。

创建、公告、绑定和关闭由调用者管理。重复公告或设备重建时创建新 Reader，等旧读取工作退出后再销毁旧 Reader。先停止本地访问线程，再 close 或销毁 Publisher / Reader。不要在 Host 回调内等待工作线程。

## 离线验证

Linux 下测试共享页算法，覆盖空状态、越界、竞争、多读取者及共享匿名页跨进程读取。

```sh
g++ -std=c++17 -O2 -pthread tests/hev2_latest.cpp -o latest
timeout 30 ./latest
```

Windows 下分别以 x86 和 x64 编译同一文件，分别命名为 writer.exe 和 reader.exe。运行 `writer.exe .\reader.exe` 检查跨位宽映射和公告。该独立测试使用模拟的 Ordered Submit，不覆盖完整桥接和实机渲染。
