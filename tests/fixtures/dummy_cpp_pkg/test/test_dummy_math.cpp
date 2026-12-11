// Copyright 2026 TeamSOBITS
//
// Licensed under the BSD 3-Clause License.

#include <gtest/gtest.h>

#include "dummy_cpp_pkg/dummy_math.hpp"

TEST(DummyMathTest, AddsNumbers)
{
  EXPECT_EQ(dummy_cpp_pkg::add(2, 3), 5);
}
