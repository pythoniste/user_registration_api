Feature: Project smoke test
  As a developer
  I want the end-to-end harness to be operational
  So that I can write behaviour-driven scenarios for the full user journey

  Scenario: The package exposes its version
    Given the user registration API package
    When I read its version
    Then the version is "0.1.0"
