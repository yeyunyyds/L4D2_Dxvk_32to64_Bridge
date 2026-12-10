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
add_test(NAME real_win32_command_trace_logging
  COMMAND ldgf_d3d9_command_trace_win_test)
