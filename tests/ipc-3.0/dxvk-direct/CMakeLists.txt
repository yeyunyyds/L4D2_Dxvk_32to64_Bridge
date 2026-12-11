cmake_minimum_required(VERSION 3.16)
project(ldb_c44_dxvk_direct_feasibility LANGUAGES CXX)
enable_testing()
add_executable(c44_dxvk_batch_probe test_c44.cpp)
target_compile_features(c44_dxvk_batch_probe PRIVATE cxx_std_17)
target_include_directories(c44_dxvk_batch_probe PRIVATE
  ${CMAKE_CURRENT_LIST_DIR}/../../../experiments/ipc-3.0/dxvk-direct)
add_test(NAME c44_dxvk_batch_probe COMMAND c44_dxvk_batch_probe)
