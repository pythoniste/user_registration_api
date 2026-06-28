Feature: User registration and activation
  As a new user, I register and then activate my account end to end.

  Scenario: A user registers, receives a code by email, and activates
    Given the API is running against the real stack
    When I register with a fresh email and password
    Then the registration succeeds
    Then an activation code is created
    When I activate with the code from the mailbox
    Then the activation succeeds
    Then the account is active

  Scenario: A user registers, receives a code by email, and wait too long before he activates
    Given the API is running against the real stack
    When I register with a fresh email and password
    Then the registration succeeds
    Then an activation code is created
    When I wait for more than one minute and activate with the code from the mailbox
    Then the activation fails
    Then the account is not active
    When I regenerate the activation code
    Then a new activation code is created
    Then the account is not active
    When I wait for more than one minute and activate with the code from the mailbox
    Then the activation fails
    Then the account is not active
    When I regenerate the activation code
    Then a new activation code is created
    Then the account is not active
    When I activate with the code from the mailbox
    Then the activation succeeds
    Then the account is active
    When I activate with the code from the mailbox again
    Then the activation fails
    Then the account is active
