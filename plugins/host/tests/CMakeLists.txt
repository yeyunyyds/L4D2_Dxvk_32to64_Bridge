cmake_minimum_required(VERSION 3.20)
project(LDGFCommandTraceResearch LANGUAGES CXX)
if(NOT WIN32 OR NOT CMAKE_SIZEOF_VOID_P EQUAL 4)
  message(FATAL_ERROR "Client command observer smoke must be Windows x86")
endif()
enable_testing()
add_executable(ldgf_d3d9_command_trace_win_test
  ldgf_d3d9_command_trace_win_test.cpp)
target_compile_features(ldgf_d3d9_command_trace_win_test PRIVATE cxx_std_17)
target_compile_definitions(ldgf_d3d9_command_trace_win_test PRIVATE WIN32_LEAN_AND_MEAN NOMINMAX)
add_test(NAME default_off_creates_no_client_log
  COMMAND ldgf_d3d9_command_trace_win_test --disabled)
add_test(NAME malformed_opt_in_creates_no_client_log
  COMMAND ldgf_d3d9_command_trace_win_test --malformed)
add_test(NAME real_win32_command_trace_logging
  COMMAND ldgf_d3d9_command_trace_win_test)
set_tests_properties(malformed_opt_in_creates_no_client_log PROPERTIES
  DEPENDS default_off_creates_no_client_log)
set_tests_properties(real_win32_command_trace_logging PROPERTIES
  DEPENDS malformed_opt_in_creates_no_client_log)

# Independent x86 fixture: inject a stub for the Bridge config interface.
add_executable(ldgf_bridge_conf_win_test ldgf_bridge_conf_win_test.cpp)
target_include_directories(ldgf_bridge_conf_win_test PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/mock-config"
  "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_features(ldgf_bridge_conf_win_test PRIVATE cxx_std_17)
target_compile_definitions(ldgf_bridge_conf_win_test PRIVATE WIN32_LEAN_AND_MEAN NOMINMAX)
add_test(NAME bridge_conf_uid3_default_off COMMAND ldgf_bridge_conf_win_test 0)
add_test(NAME bridge_conf_uid3_enabled COMMAND ldgf_bridge_conf_win_test 1)
