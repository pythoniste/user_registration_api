Feature: User registration and activation
  As a new user, I register and then activate my account end to end.

  Scenario: A user registers, receives a code by email, and activates
    Given the API is running against the real stack
    When I register with a fresh email and password
    Then the registration succeeds
    When I activate with the code from the mailbox
    Then the account is active
