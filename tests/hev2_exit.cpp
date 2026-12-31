// SPDX-License-Identifier: MIT
#include "../scripts/hev2_exit.h"
#include <thread>
int main() {
  Hev2ClientExit client;
  if (!client.shouldCheckReport(false) || !client.shouldCheckReport(true)) return 1;
  std::thread worker([&] { client.onTerminate(); });
  worker.join();
  if (client.shouldCheckReport(false) || !client.shouldCheckReport(true)) return 2;
  client.onTerminate();
  return client.shouldCheckReport(false) ? 3 : 0;
}
